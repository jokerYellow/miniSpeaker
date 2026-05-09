import AVFoundation
import Foundation

let args = Array(CommandLine.arguments.dropFirst())
let targetSampleRate = Double(args.first ?? "16000") ?? 16000.0

// Test mode: when stdout is a terminal (not piped to another process),
// record for testDuration seconds and write a WAV file instead of streaming raw PCM.
let isTestMode = isatty(STDOUT_FILENO) != 0
let testDuration: Double = Double(args.dropFirst().first ?? "5") ?? 5.0
let testOutputURL = URL(fileURLWithPath: "capture_test.wav")

func writeWAV(samples: [Int16], sampleRate: Int, to url: URL) throws {
    var data = Data()
    let numChannels = UInt16(1)
    let bitsPerSample = UInt16(16)
    let byteRate = UInt32(sampleRate) * UInt32(numChannels) * UInt32(bitsPerSample) / 8
    let blockAlign = numChannels * bitsPerSample / 8
    let dataSize = UInt32(samples.count * MemoryLayout<Int16>.size)
    let chunkSize = UInt32(36) + dataSize

    func appendLE<T: FixedWidthInteger>(_ v: T) {
        var le = v.littleEndian
        data.append(contentsOf: Swift.withUnsafeBytes(of: &le) { Array($0) })
    }

    data.append("RIFF".data(using: .ascii)!)
    appendLE(chunkSize)
    data.append("WAVE".data(using: .ascii)!)
    data.append("fmt ".data(using: .ascii)!)
    appendLE(UInt32(16))
    appendLE(UInt16(1)) // PCM
    appendLE(numChannels)
    appendLE(UInt32(sampleRate))
    appendLE(byteRate)
    appendLE(blockAlign)
    appendLE(bitsPerSample)
    data.append("data".data(using: .ascii)!)
    appendLE(dataSize)
    samples.forEach { s in
        var le = s.littleEndian
        data.append(contentsOf: Swift.withUnsafeBytes(of: &le) { Array($0) })
    }

    try data.write(to: url)
}

var collectedSamples = [Int16]()

// Generate a sine-wave buffer at the given frequency for use as AEC reference output.
func makeSineToneBuffer(engine: AVAudioEngine, frequency: Double = 440.0) -> (AVAudioPlayerNode, AVAudioPCMBuffer)? {
    let format = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!
    let frameCount = AVAudioFrameCount(format.sampleRate) // 1 second
    guard let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: frameCount) else { return nil }
    buffer.frameLength = frameCount
    let channelData = buffer.floatChannelData![0]
    for i in 0..<Int(frameCount) {
        channelData[i] = 0.5 * Float(sin(2.0 * Double.pi * frequency * Double(i) / format.sampleRate))
    }
    let player = AVAudioPlayerNode()
    engine.attach(player)
    engine.connect(player, to: engine.mainMixerNode, format: format)
    return (player, buffer)
}

let authorization = AVCaptureDevice.authorizationStatus(for: .audio)
if authorization == .notDetermined {
    let semaphore = DispatchSemaphore(value: 0)
    AVCaptureDevice.requestAccess(for: .audio) { _ in
        semaphore.signal()
    }
    semaphore.wait()
}

if AVCaptureDevice.authorizationStatus(for: .audio) != .authorized {
    FileHandle.standardError.write("microphone permission is not authorized\n".data(using: .utf8)!)
    exit(3)
}

let engine = AVAudioEngine()
let inputNode = engine.inputNode

do {
    try inputNode.setVoiceProcessingEnabled(true)
    inputNode.isVoiceProcessingInputMuted = false
    inputNode.isVoiceProcessingBypassed = false
} catch {
    FileHandle.standardError.write("failed to enable voice processing: \(error)\n".data(using: .utf8)!)
    exit(2)
}

let inputFormat = inputNode.outputFormat(forBus: 0)
guard let outputFormat = AVAudioFormat(
    commonFormat: .pcmFormatInt16,
    sampleRate: targetSampleRate,
    channels: 1,
    interleaved: true
) else {
    FileHandle.standardError.write("failed to create output format\n".data(using: .utf8)!)
    exit(2)
}

let stdout = FileHandle.standardOutput
var debugBufferCount = 0
var recordingStartTime: Date? = nil

func int16Stats(_ samples: [Int16]) -> (Double, Int32) {
    guard !samples.isEmpty else { return (0, 0) }
    var squareSum = 0.0
    var peak: Int32 = 0
    for sample in samples {
        let value = Int32(sample)
        squareSum += Double(value * value)
        peak = max(peak, abs(value))
    }
    return (sqrt(squareSum / Double(samples.count)), peak)
}

func floatStats(_ buffer: AVAudioPCMBuffer) -> (Double, Double) {
    guard let data = buffer.floatChannelData, buffer.frameLength > 0 else {
        return (0, 0)
    }
    var squareSum = 0.0
    var peak = 0.0
    for index in 0..<Int(buffer.frameLength) {
        let value = Double(data[0][index])
        squareSum += value * value
        peak = max(peak, abs(value))
    }
    return (sqrt(squareSum / Double(buffer.frameLength)), peak)
}

func convertToInt16Mono(_ buffer: AVAudioPCMBuffer, targetSampleRate: Double) -> [Int16] {
    guard let channelData = buffer.floatChannelData, buffer.frameLength > 0 else {
        return []
    }
    let inputSampleRate = buffer.format.sampleRate
    let inputFrames = Int(buffer.frameLength)
    let inputChannels = Int(buffer.format.channelCount)
    let outputFrames = max(1, Int((Double(inputFrames) * targetSampleRate / inputSampleRate).rounded()))
    var output = [Int16]()
    output.reserveCapacity(outputFrames)

    for outputIndex in 0..<outputFrames {
        let sourcePosition = Double(outputIndex) * inputSampleRate / targetSampleRate
        let leftIndex = min(inputFrames - 1, max(0, Int(sourcePosition.rounded(.down))))
        let rightIndex = min(inputFrames - 1, leftIndex + 1)
        let fraction = Float(sourcePosition - Double(leftIndex))

        var mixedSample: Float = 0
        for channel in 0..<max(1, inputChannels) {
            let left = channelData[channel][leftIndex]
            let right = channelData[channel][rightIndex]
            mixedSample += left + (right - left) * fraction
        }
        mixedSample /= Float(max(1, inputChannels))

        let scaled = max(-1.0, min(1.0, mixedSample)) * Float(Int16.max)
        output.append(Int16(scaled.rounded()))
    }
    return output
}

inputNode.installTap(onBus: 0, bufferSize: 1024, format: inputFormat) { buffer, _ in
    let samples = convertToInt16Mono(buffer, targetSampleRate: targetSampleRate)
    if samples.isEmpty {
        return
    }

    debugBufferCount += 1
    if debugBufferCount % 50 == 0 {
        let inputStats = floatStats(buffer)
        let outputStats = int16Stats(samples)
        FileHandle.standardError.write(
            "voice processing levels input_rms=\(inputStats.0) input_peak=\(inputStats.1) output_rms=\(outputStats.0) output_peak=\(outputStats.1)\n"
                .data(using: .utf8)!
        )
    }

    if isTestMode {
        if recordingStartTime == nil {
            recordingStartTime = Date()
        }
        collectedSamples.append(contentsOf: samples)

        let elapsed = Date().timeIntervalSince(recordingStartTime!)
        let progress = min(1.0, elapsed / testDuration)
        let bar = String(repeating: "=", count: Int(progress * 20))
        let remaining = max(0, testDuration - elapsed)
        FileHandle.standardError.write(
            "\r[\(bar.padding(toLength: 20, withPad: " ", startingAt: 0))] \(String(format: "%.1f", remaining))s remaining  "
                .data(using: .utf8)!
        )

        if elapsed >= testDuration {
            FileHandle.standardError.write("\nRecorded \(collectedSamples.count) samples, writing \(testOutputURL.lastPathComponent)...\n".data(using: .utf8)!)
            do {
                try writeWAV(samples: collectedSamples, sampleRate: Int(targetSampleRate), to: testOutputURL)
                let duration = Double(collectedSamples.count) / targetSampleRate
                FileHandle.standardError.write("Saved \(testOutputURL.path) (\(String(format: "%.2f", duration))s, \(Int(targetSampleRate)) Hz mono 16-bit)\n".data(using: .utf8)!)
            } catch {
                FileHandle.standardError.write("Failed to write WAV: \(error)\n".data(using: .utf8)!)
            }
            exit(0)
        }
    } else {
        samples.withUnsafeBufferPointer { pointer in
            if let baseAddress = pointer.baseAddress {
                stdout.write(Data(bytes: baseAddress, count: samples.count * MemoryLayout<Int16>.size))
            }
        }
    }
}

do {
    try engine.start()
    if isTestMode {
        FileHandle.standardError.write(
            "Test mode: recording \(testDuration)s at \(Int(targetSampleRate)) Hz with voice processing (AEC) enabled\n"
                .data(using: .utf8)!
        )
        FileHandle.standardError.write(
            "Output: \(testOutputURL.path)\n".data(using: .utf8)!
        )
        // Play a 440 Hz sine tone through the same engine so AEC has a real reference
        // signal to cancel. The tone should be absent (or greatly attenuated) in the
        // recorded WAV if AEC is working correctly.
        if let (player, toneBuffer) = makeSineToneBuffer(engine: engine) {
            player.scheduleBuffer(toneBuffer, at: nil, options: .loops)
            player.play()
            FileHandle.standardError.write(
                "Playing 440 Hz sine tone through speakers as AEC reference signal\n".data(using: .utf8)!
            )
        }
    } else {
        FileHandle.standardError.write(
            "voice processing enabled input_rate=\(inputFormat.sampleRate) output_rate=\(targetSampleRate)\n"
                .data(using: .utf8)!
        )
    }
    RunLoop.current.run()
} catch {
    FileHandle.standardError.write("failed to start audio engine: \(error)\n".data(using: .utf8)!)
    exit(2)
}
