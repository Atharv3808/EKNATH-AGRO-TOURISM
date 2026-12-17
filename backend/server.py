"""
Production Waitress WSGI entrypoint & management runner for packaged Windows desktop deployment.
"""
import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("REDIS_ENABLED", "false")
os.environ.setdefault("SERVE_LOCAL_MEDIA", "true")
os.environ.setdefault("SERVE_FRONTEND_SPA", "true")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "manage":
        from django.core.management import execute_from_command_line

        execute_from_command_line(["manage.py", *sys.argv[2:]])
        return

    import django

    django.setup()
    from django.core.wsgi import get_wsgi_application
    from waitress import serve

    host = os.environ.get("EKNATH_HOST", "127.0.0.1")
    port = int(os.environ.get("EKNATH_PORT", "8765"))
    app = get_wsgi_application()
    serve(app, host=host, port=port, threads=8)


if __name__ == "__main__":
    main()
