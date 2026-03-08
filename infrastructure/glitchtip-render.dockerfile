# GlitchTip Dockerfile for Render
# Based on official GlitchTip image with Render-specific configuration

FROM glitchtip/glitchtip:latest

# Render-specific settings
ENV PORT=8000
ENV WEB_CONCURRENCY=2

# Health check for Render
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/_health/ || exit 1

# Expose port
EXPOSE 8000

# Run GlitchTip
CMD ["./start.sh"]
