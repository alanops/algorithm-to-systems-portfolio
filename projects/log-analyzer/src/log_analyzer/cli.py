import click
import yaml
import sys
from pathlib import Path
from typing import Optional

from .analyzer import LogAnalyzer, StreamingAnalyzer, AnalyzerConfig
from .window import TimeWindow, CountWindow
from .parsers import LogFormat
from .alerts import AlertManager, WebhookHandler, EmailHandler, SlackHandler, AlertChannel


def parse_window_spec(window_spec: str):
    """Parse window specification like '60s' or '1000'"""
    if window_spec.endswith(('s', 'm', 'h')):
        # Time-based window
        multipliers = {'s': 1, 'm': 60, 'h': 3600}
        unit = window_spec[-1]
        value = int(window_spec[:-1])
        return TimeWindow(value * multipliers[unit])
    else:
        # Count-based window
        return CountWindow(int(window_spec))


@click.command()
@click.argument('log_files', nargs=-1, required=True, type=click.Path(exists=True))
@click.option('--window', '-w', default='60s', help='Window size (e.g., 60s, 5m, 1000)')
@click.option('--threshold', '-t', default=0.05, type=float, help='Error rate threshold (0.0-1.0)')
@click.option('--format', '-f', type=click.Choice(['nginx', 'apache', 'json', 'syslog']),
              help='Log format (auto-detected if not specified)')
@click.option('--webhook', help='Webhook URL for alerts')
@click.option('--email-to', multiple=True, help='Email addresses for alerts')
@click.option('--slack', help='Slack webhook URL')
@click.option('--follow', '-f', is_flag=True, help='Follow log file (like tail -f)')
@click.option('--config', '-c', type=click.Path(exists=True), help='Configuration file')
@click.option('--workers', '-j', default=4, type=int, help='Number of worker threads')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
def main(log_files, window, threshold, format, webhook, email_to, slack, follow, config, workers, verbose):
    """Real-time log analyzer using sliding window algorithm"""
    
    # Load config file if provided
    if config:
        with open(config, 'r') as f:
            cfg = yaml.safe_load(f)
    else:
        cfg = {}
        
    # Build configuration
    window_obj = parse_window_spec(window)
    
    analyzer_config = AnalyzerConfig(
        window=window_obj,
        error_threshold=threshold,
        log_format=LogFormat(format) if format else None,
        alert_cooldown=cfg.get('alert_cooldown', 300)
    )
    
    # Set up alert manager
    alert_manager = AlertManager(cooldown_seconds=analyzer_config.alert_cooldown)
    
    # Add webhook handler
    if webhook:
        alert_manager.add_handler(AlertChannel.WEBHOOK, WebhookHandler(webhook))
        
    # Add email handler
    if email_to and 'email' in cfg:
        email_cfg = cfg['email']
        handler = EmailHandler(
            smtp_host=email_cfg['smtp_host'],
            smtp_port=email_cfg['smtp_port'],
            username=email_cfg['username'],
            password=email_cfg['password'],
            from_email=email_cfg['from'],
            to_emails=list(email_to)
        )
        alert_manager.add_handler(AlertChannel.EMAIL, handler)
        
    # Add Slack handler
    if slack:
        alert_manager.add_handler(AlertChannel.SLACK, SlackHandler(slack))
        
    # Custom alert callback for CLI output
    def on_alert(alert):
        click.echo(click.style(f"\n⚠️  ALERT: {alert.message}", fg='red', bold=True))
        if verbose:
            click.echo(f"   Error rate: {alert.error_rate:.2%}")
            click.echo(f"   Threshold: {alert.threshold:.2%}")
            click.echo(f"   Total requests: {alert.window_stats['total_requests']}")
            click.echo(f"   Errors: {alert.window_stats['error_count']}")
            
    analyzer_config.on_alert = on_alert
    
    # Create analyzer
    if workers > 1:
        analyzer = StreamingAnalyzer(analyzer_config, num_workers=workers)
    else:
        analyzer = LogAnalyzer(analyzer_config)
        
    # Inject alert manager
    analyzer.alert_manager = alert_manager
    
    # Start analyzer
    analyzer.start()
    
    # Status output
    if verbose:
        click.echo(f"Starting log analyzer...")
        click.echo(f"  Window: {window}")
        click.echo(f"  Threshold: {threshold:.1%}")
        click.echo(f"  Workers: {workers}")
        click.echo(f"  Files: {', '.join(log_files)}")
        click.echo("")
        
    try:
        # Process files
        for file_path in log_files:
            if verbose:
                click.echo(f"Processing {file_path}...")
                
            analyzer.process_file(file_path, follow=follow)
            
            if not follow:
                # Print final stats
                stats = analyzer.get_stats()
                metrics = analyzer.get_metrics()
                
                click.echo(f"\nAnalysis complete for {file_path}:")
                click.echo(f"  Processed: {metrics['processed_count']:,} lines")
                click.echo(f"  Error rate: {stats.error_rate:.2%}")
                click.echo(f"  Errors: {stats.error_count:,}")
                click.echo(f"  Success: {stats.success_count:,}")
                
                if verbose and stats.top_error_paths():
                    click.echo("\nTop error paths:")
                    for path, count in stats.top_error_paths(5):
                        click.echo(f"    {path}: {count} errors")
                        
    except KeyboardInterrupt:
        click.echo("\nStopping analyzer...")
        analyzer.stop()
        
        # Final metrics
        if verbose:
            metrics = analyzer.get_metrics()
            click.echo(f"\nFinal metrics:")
            click.echo(f"  Total processed: {metrics['processed_count']:,}")
            click.echo(f"  Dropped: {metrics['dropped_count']:,}")
            click.echo(f"  Final error rate: {metrics['error_rate']:.2%}")
            
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    finally:
        analyzer.stop()


if __name__ == '__main__':
    main()