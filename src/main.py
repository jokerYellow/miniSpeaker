"""Voice Assistant main entry point.

Usage:
    python src/main.py [--mock] [--config CONFIG_PATH]
"""

import sys
import argparse
from pathlib import Path
import time

from lib.config import AssistantConfig
from lib.exceptions import ConfigurationError
from lib.personas import PERSONAS, DEFAULT_PERSONA_KEY
from services.realtime_session import RealtimeSession
from services.aec_debug_collector import AECDebugCollector
from services.aec_debug_server import AECDebugServer
from services.realtime_session_controller import RealtimeSessionController


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Voice Assistant realtime session"
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use mock implementations (for testing without hardware)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/.env",
        help="Path to configuration file (default: config/.env)",
    )
    parser.add_argument(
        "--persona",
        type=str,
        default=None,
        choices=list(PERSONAS.keys()),
        help=f"Persona to use (default: {DEFAULT_PERSONA_KEY}). "
             + ", ".join(f"{k}={v.display_name}" for k, v in PERSONAS.items()),
    )
    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_arguments()
    aec_debug_server = None
    controller = None

    try:
        # Load configuration
        config = AssistantConfig.from_env(args.config)
        if args.persona:
            config.persona = args.persona
        aec_debug_collector = None

        # Initialize logging - configure root logger for all modules
        import logging
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, config.log_level.upper()))
        
        # Remove existing handlers
        root_logger.handlers.clear()
        
        # Create log directory
        log_path = Path(config.log_file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # File handler
        from logging.handlers import RotatingFileHandler
        file_handler = RotatingFileHandler(
            config.log_file_path,
            maxBytes=config.log_max_size_mb * 1024 * 1024,
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, config.log_level.upper()))
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # Log startup info
        logger = logging.getLogger("realtime_session")
        logger.info("=" * 60)
        logger.info("Voice Assistant Starting")
        logger.info(f"Config: {args.config}")
        logger.info(f"Mock mode: {args.mock}")
        logger.info("Realtime provider: %s", config.realtime_provider)
        logger.info(f"Persona: {config.persona}")
        logger.info(f"Log level: {config.log_level}")
        logger.info(f"Log file: {config.log_file_path}")
        logger.info("=" * 60)

        if config.aec_debug_web_enabled:
            debug_dir = Path(config.audio_save_path) / "aec_debug"
            aec_debug_collector = AECDebugCollector(
                base_dir=debug_dir,
                max_windows=config.aec_debug_max_windows,
            )
            controller = RealtimeSessionController(
                lambda: RealtimeSession(
                    config,
                    use_mock=args.mock,
                    aec_debug_collector=aec_debug_collector,
                ),
                auto_start=True,
                before_start_callback=aec_debug_collector.reset,
                after_stop_callback=aec_debug_collector.finalize_recording,
            )
            aec_debug_server = AECDebugServer(
                collector=aec_debug_collector,
                controller=controller,
                host="127.0.0.1",
                port=config.aec_debug_web_port,
            )
            aec_debug_server.start()
            logger.info(
                "AEC debug monitor running at http://127.0.0.1:%s",
                aec_debug_server.port,
            )
            while True:
                time.sleep(0.5)

        else:
            # Initialize and start realtime session
            session = RealtimeSession(
                config,
                use_mock=args.mock,
                aec_debug_collector=aec_debug_collector,
                pre_stop_callback=aec_debug_server.stop if aec_debug_server is not None else None,
            )
            session.start()

    except ConfigurationError as e:
        if controller is not None:
            controller.shutdown()
        if aec_debug_server is not None:
            aec_debug_server.stop()
        print(f"❌ 配置错误: {e}")
        print(f"💡 请检查 {args.config} 文件是否正确配置")
        sys.exit(1)

    except KeyboardInterrupt:
        if controller is not None:
            controller.shutdown()
        if aec_debug_server is not None:
            aec_debug_server.stop()
        print("\n👋 再见！")
        if 'logger' in locals():
            logger.info("Voice Assistant stopped by user")
        sys.exit(0)

    except Exception as e:
        if controller is not None:
            controller.shutdown()
        if aec_debug_server is not None:
            aec_debug_server.stop()
        print(f"❌ 启动失败: {e}")
        import traceback
        traceback.print_exc()
        if 'logger' in locals():
            logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
