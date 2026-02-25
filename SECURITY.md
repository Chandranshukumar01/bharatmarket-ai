# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability in BharatMarket AI, please report it responsibly:

1. **Do not** create a public GitHub issue
2. Email security concerns to: security@bharatmarket.ai
3. Include detailed steps to reproduce the vulnerability
4. Allow up to 48 hours for initial response
5. We will coordinate disclosure timeline with you

## Security Measures

### Dependency Management

We follow these practices for secure dependency management:

1. **Pin Critical Dependencies**: All security-sensitive dependencies are pinned to specific versions:
   - `PyJWT==2.8.0` - Authentication tokens
   - `requests==2.31.0` - HTTP client
   - `langchain==0.1.20` - LLM orchestration

2. **Automated Scanning**: 
   - CodeQL runs on every PR and weekly (Monday 2:30 UTC)
   - Bandit scans for Python security issues
   - pip-audit checks for known CVEs

3. **Update Process**:
   ```bash
   # Check for vulnerabilities
   pip-audit --desc --format=json
   
   # Update pinned dependencies (requires security review)
   pip install --upgrade <package>
   pip freeze | grep <package> >> requirements/base.txt
   ```

### Security Headers

The application implements the following security headers via middleware:

- `X-Content-Type-Options: nosniff` - Prevents MIME sniffing
- `X-Frame-Options: DENY` - Prevents clickjacking
- `X-XSS-Protection: 1; mode=block` - XSS filter
- `Referrer-Policy: strict-origin-when-cross-origin` - Referrer control
- `Content-Security-Policy` - Resource loading restrictions
- `Permissions-Policy` - Feature access control

### Authentication & Authorization

- JWT tokens via Clerk Authentication
- Rate limiting: 100 requests/minute per IP
- API key validation for service-to-service calls
- CORS restricted to specific origins

### Data Protection

- Environment variables for secrets (never commit `.env`)
- SQL injection prevention via SQLAlchemy ORM
- XSS protection via Pydantic validation
- Input sanitization on all endpoints

## Security Checklist

Before deploying to production:

- [ ] Run `bandit -r backend/` - no high severity issues
- [ ] Run `pip-audit` - no known CVEs in dependencies
- [ ] Verify `SECRET_KEY` and API keys are set via environment
- [ ] Confirm CORS origins are restricted (not `*`)
- [ ] Enable HTTPS-only cookies
- [ ] Review CodeQL scan results
- [ ] Check that `DEBUG=False` in production

## Known Security Considerations

### Current Limitations

1. **Simulation Mode**: Neo4j in simulation mode for demo (not production)
2. **Demo Data**: Synthetic data uses `random` module (marked with `# nosec B311`)
3. **WhatsApp Simulation**: Message delivery simulated for development

### Approved Exceptions

The following Bandit warnings are accepted with `# nosec` comments:

- **B311**: `random` module usage for demo/synthetic data generation
  - Not used for cryptography or security tokens
  - Only for generating sample campaign data and simulations

## Security Testing

### Running Security Scans

```bash
# Bandit (Python security linter)
bandit -r backend/ -f json -o bandit-report.json

# pip-audit (dependency CVE checker)
pip-audit --desc

# CodeQL (via GitHub Actions)
# Runs automatically on PRs to main/master/develop
```

### CI/CD Security

GitHub Actions workflow includes:
1. CodeQL analysis for Python
2. Dependency review on PRs
3. Security event reporting to GitHub Security tab

## Contact

Security Team: security@bharatmarket.ai
Response Time: 48 hours for initial acknowledgment
