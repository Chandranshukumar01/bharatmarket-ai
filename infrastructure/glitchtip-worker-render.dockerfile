# GlitchTip Background Worker Dockerfile for Render
FROM glitchtip/glitchtip:latest

# Run GlitchTip worker processes
CMD ["./start-worker.sh"]
