# Security Guide

This document covers security features, best practices, and incident response procedures for the LLM Agent Template.

## Table of Contents

1. [Overview](#overview)
2. [PII Redaction](#pii-redaction)
3. [Input Moderation](#input-moderation)
4. [Row-Level Security (RLS)](#row-level-security-rls)
5. [Rate Limiting](#rate-limiting)
6. [Security Headers](#security-headers)
7. [Data Retention](#data-retention)
8. [Production Deployment Checklist](#production-deployment-checklist)
9. [Incident Response](#incident-response)
10. [Security Testing](#security-testing)

---

## Overview

The LLM Agent Template implements defense-in-depth security with multiple layers:

- **Input Validation**: Moderation hooks detect injection attacks and malicious content
- **PII Protection**: Automatic redaction of sensitive information in logs and traces
- **Rate Limiting**: Protection against abuse and DoS attacks
- **Secure Headers**: HTTP security headers prevent common web vulnerabilities
- **Database Security**: RLS policies for multi-tenant isolation
- **API Key Management**: Secure handling and rotation of credentials

**Security Principle**: *Never trust user input. Validate, sanitize, and monitor everything.*

---

## PII Redaction

### What is Redacted

The system automatically redacts the following PII types:

- **Email addresses**: `user@example.com` → `[EMAIL]`
- **Phone numbers**: `555-123-4567` → `[PHONE]`
- **Social Security Numbers**: `123-45-6789` → `[SSN]`
- **Credit card numbers**: `4532-1234-5678-9010` → `[CREDIT_CARD]`
- **API keys and tokens**: `sk-abc123...` → `[API_KEY]` or `[OPENAI_KEY]`
- **IP addresses** (optional): `192.168.1.1` → `[IP_ADDRESS]`
- **Street addresses** (optional): `123 Main St` → `[ADDRESS]`

### Configuration

Enable/disable redaction in `.env`:

```bash
# PII Redaction Configuration
SECURITY_PII_REDACTION_ENABLED=true
SECURITY_REDACT_EMAILS=true
SECURITY_REDACT_PHONES=true
SECURITY_REDACT_SSN=true
SECURITY_REDACT_CREDIT_CARDS=true
SECURITY_REDACT_API_KEYS=true
SECURITY_REDACT_IP_ADDRESSES=false  # May cause false positives
SECURITY_REDACT_ADDRESSES=false     # May cause false positives
```

### Where Redaction Applies

1. **Application Logs**: All log output is filtered through `PIIRedactingFilter`
2. **LangSmith Traces**: Inputs and outputs are redacted before sending to LangSmith
3. **Error Messages**: Exception details are redacted before logging

### Custom PII Patterns

Add custom patterns in your application code:

```python
from backend.security import configure_default_redactor
import re

# Add custom pattern for project codes (e.g., "PROJ-1234")
custom_patterns = {
    "PROJECT_CODE": re.compile(r'\b[A-Z]{2,4}-\d{4,6}\b')
}

configure_default_redactor(
    enabled=True,
    custom_patterns=custom_patterns
)
```

### Limitations

⚠️ **Important**: PII redaction is NOT foolproof:

- **False Negatives**: Obfuscated or unusual formats may not be detected
- **False Positives**: Some legitimate data may be redacted (e.g., version numbers like "1.2.3.4")
- **Performance**: Extensive regex matching on very large texts may impact latency

**Best Practice**: Combine redaction with:
- Encryption at rest and in transit
- Access controls and authentication
- Regular security audits
- User consent and privacy policies

---

## Input Moderation

### Moderation Checks

The system validates all user inputs through moderation hooks:

1. **Injection Attack Detection**
   - SQL injection patterns (UNION SELECT, OR 1=1, DROP TABLE, etc.)
   - Command injection (shell metacharacters, dangerous commands)
   - XSS attacks (script tags, event handlers, javascript: protocol)

2. **Content Length Validation**
   - Hard limit: Maximum allowed length (default: 50,000 characters)
   - Soft limit: Warning threshold for unusually long content (default: 10,000)

3. **Blocked Patterns/Strings**
   - Custom regex patterns
   - Exact string matches (case-sensitive or insensitive)

### Configuration

Configure moderation in `.env`:

```bash
# Input Moderation Configuration
SECURITY_MODERATION_ENABLED=true
SECURITY_MODERATION_CHECK_INJECTION=true
SECURITY_MODERATION_CHECK_LENGTH=true
SECURITY_MODERATION_MAX_CONTENT_LENGTH=50000
SECURITY_MODERATION_STRICT_MODE=false  # false = flag suspicious, true = block
SECURITY_MODERATION_BLOCKED_STRINGS=spam,advertisement,forbidden
```

### Moderation Decisions

- **ALLOW**: Content is safe, proceed with processing
- **FLAG**: Content is suspicious, log warning but allow (monitoring recommended)
- **BLOCK**: Content is malicious, reject with HTTP 400 error

### Custom Moderation Hooks

Extend moderation with custom logic:

```python
from backend.security.moderation import ModerationHook, ModerationResult, ModerationDecision

class CustomContentHook(ModerationHook):
    def moderate(self, content: str, context: dict | None = None) -> ModerationResult:
        # Custom validation logic
        if "forbidden_term" in content.lower():
            return ModerationResult(
                decision=ModerationDecision.BLOCK,
                reason="Content contains forbidden term",
                confidence=1.0
            )
        return ModerationResult(
            decision=ModerationDecision.ALLOW,
            reason="Content passed custom check"
        )

# Add to service at startup
from backend.security import get_moderation_service
service = get_moderation_service()
service.add_hook(CustomContentHook())
```

### False Positives

Moderation may flag legitimate content:

- **SQL References**: Discussing SQL in educational context
- **Code Examples**: Sharing legitimate code snippets
- **Technical Terms**: Security research and documentation

**Mitigation**:
- Use `strict_mode=false` for production (flag instead of block)
- Monitor flagged content for patterns
- Whitelist known-safe users/sessions (implement custom hook)
- Provide user feedback and appeal mechanism

---

## Row-Level Security (RLS)

### Overview

RLS ensures database-level isolation in multi-tenant deployments. Each user can only access their own data through PostgreSQL policies.

**Status**: ✅ **Fully Implemented** (v0.1.0+)

### Quick Start

1. **Run the migration**:
   ```bash
   cd backend
   alembic upgrade head
   ```

2. **Enable RLS in configuration**:
   ```bash
   # In .env
   SECURITY_RLS_ENABLED=true
   SECURITY_RLS_STRICT_MODE=false
   ```

3. **Use RLS-aware methods**:
   ```python
   from backend.memory.store import MemoryStore

   store = MemoryStore()

   # Automatically enforces user isolation
   session = await store.get_or_create_session_rls(
       session_id="session456",
       user_id="user123"  # From JWT token or auth system
   )

   messages = await store.get_messages_rls(
       session_id="session456",
       user_id="user123"
   )
   ```

### RLS Policies

The migration creates policies for:

- **`sessions` table**: Users can only access sessions where `user_id` matches
- **`messages` table**: Users can only access messages from their sessions
- **`documents` table**: Users can only access documents where `owner` matches
- **`chunks` table**: Users can only access chunks from their documents

### Features

- ✅ Database-level enforcement (defense in depth)
- ✅ Automatic user isolation by `user_id`
- ✅ Admin bypass for migrations and background jobs
- ✅ Context manager for safe RLS context handling
- ✅ Integration with JWT authentication
- ✅ Comprehensive test coverage
- ✅ Performance optimized with proper indexing

### Documentation

For complete RLS implementation details, see **[docs/RLS.md](RLS.md)**:
- Architecture and design
- Setup and configuration
- Usage patterns and code examples
- Authentication integration (JWT, sessions)
- Admin operations
- Testing strategies
- Performance optimization
- Troubleshooting guide

Call this at the start of each request after authentication.

### Testing RLS

Test RLS policies thoroughly:

```python
import pytest
from sqlalchemy import text

async def test_rls_isolation(db_session):
    """Test that users can't access other users' data."""
    # Set user context
    await db_session.execute(text("SET app.current_user_id = 'user1'"))

    # User1 creates a session
    session = Session(id="sess1", user_id="user1")
    db_session.add(session)
    await db_session.commit()

    # Switch to user2
    await db_session.execute(text("SET app.current_user_id = 'user2'"))

    # User2 should not see user1's session
    result = await db_session.execute(
        text("SELECT * FROM sessions WHERE id = 'sess1'")
    )
    assert result.rowcount == 0  # No rows returned
```

### RLS Migration Guide

1. **Enable RLS** on each table
2. **Create policies** for user isolation and admin access
3. **Update application** to set user context on each request
4. **Test thoroughly** with multiple user scenarios
5. **Monitor** for RLS policy violations in logs

---

## Rate Limiting

### Configuration

Rate limiting is implemented via SlowAPI middleware:

```bash
# Rate Limiting Configuration
RATE_LIMIT_ENABLED=true
RATE_LIMIT_REQUESTS=10    # Max requests per period
RATE_LIMIT_PERIOD=60      # Period in seconds
```

This allows 10 requests per 60 seconds (1 minute) per IP address.

### Per-Endpoint Limits

Customize limits for specific endpoints:

```python
from slowapi import Limiter

limiter = app.state.limiter

@router.post("/chat")
@limiter.limit("5/minute")  # Stricter limit for expensive operations
async def chat(...):
    pass

@router.get("/status")
@limiter.limit("30/minute")  # More relaxed for cheap operations
async def status(...):
    pass
```

### Rate Limit Headers

Responses include rate limit headers:
- `X-RateLimit-Limit`: Total requests allowed
- `X-RateLimit-Remaining`: Requests remaining
- `X-RateLimit-Reset`: Timestamp when limit resets

### Bypass Rate Limiting (Development)

Disable for local testing:

```bash
RATE_LIMIT_ENABLED=false
```

⚠️ **Never disable in production** unless behind a WAF or API gateway with rate limiting.

---

## Security Headers

### Implemented Headers

The application automatically adds security headers via middleware:

```python
# X-Content-Type-Options: nosniff
# Prevents MIME type sniffing

# X-Frame-Options: DENY
# Prevents clickjacking attacks

# X-XSS-Protection: 1; mode=block
# Enables browser XSS protection

# Strict-Transport-Security: max-age=31536000; includeSubDomains
# Enforces HTTPS for 1 year
```

### Content Security Policy (CSP)

Add CSP for additional protection:

```python
@app.middleware("http")
async def add_csp_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https://api.openai.com https://api.smith.langchain.com"
    )
    return response
```

Adjust based on your frontend requirements.

---

## Data Retention

### Retention Policies

Define retention periods for different data types:

| Data Type | Retention Period | Rationale |
|-----------|------------------|-----------|
| Chat Messages | 90 days | Conversational context, user privacy |
| RAG Documents | Indefinite | User-uploaded, explicit retention |
| Traces (LangSmith) | 30 days | Debugging and observability |
| Logs | 30 days (production) | Compliance and troubleshooting |
| Error Logs | 90 days | Extended troubleshooting |

### Implementing Retention

Create a scheduled cleanup job:

```python
from datetime import datetime, timedelta
from sqlalchemy import text

async def cleanup_old_messages():
    """Delete messages older than 90 days."""
    cutoff_date = datetime.utcnow() - timedelta(days=90)

    await db_session.execute(
        text("DELETE FROM messages WHERE created_at < :cutoff"),
        {"cutoff": cutoff_date}
    )
    await db_session.commit()
```

Schedule via cron or background worker:

```bash
# Run daily at 2 AM
0 2 * * * python -m backend.scripts.cleanup_old_data
```

### User Data Deletion

Implement GDPR-compliant data deletion:

```python
async def delete_user_data(user_id: str):
    """Delete all data for a user (GDPR right to erasure)."""
    # Delete sessions and messages (cascade)
    await db_session.execute(
        text("DELETE FROM sessions WHERE user_id = :user_id"),
        {"user_id": user_id}
    )

    # Delete documents and chunks
    await db_session.execute(
        text("DELETE FROM documents WHERE owner_id = :user_id"),
        {"user_id": user_id}
    )

    # Delete from external services (LangSmith traces, etc.)
    # Note: May require manual intervention or API calls

    await db_session.commit()
```

---

## Production Deployment Checklist

### Pre-Deployment

- [ ] **Environment Variables**: All secrets set via secure secrets manager (AWS Secrets Manager, HashiCorp Vault)
- [ ] **PII Redaction**: Enabled with appropriate patterns for your domain
- [ ] **Input Moderation**: Enabled with strict_mode=false for production
- [ ] **Rate Limiting**: Enabled with appropriate limits
- [ ] **HTTPS**: TLS certificate configured, HSTS header enabled
- [ ] **Database RLS**: Policies created and tested
- [ ] **API Keys**: Rotated and stored securely
- [ ] **CORS**: Origins restricted to known frontend domains
- [ ] **Logging**: Centralized logging configured (CloudWatch, Datadog, etc.)
- [ ] **Monitoring**: Alerts configured for security events

### Post-Deployment

- [ ] **Security Scan**: Run vulnerability scanner (OWASP ZAP, Burp Suite)
- [ ] **Penetration Test**: Conduct professional pentest for production systems
- [ ] **Dependency Audit**: Run `pip-audit` or `safety check` for known vulnerabilities
- [ ] **Secrets Rotation**: Establish rotation schedule (90 days for API keys)
- [ ] **Backup & Recovery**: Test data backup and restoration procedures
- [ ] **Incident Response Plan**: Document and test incident response procedures

### Ongoing Maintenance

- [ ] **Weekly**: Review security logs and flagged content
- [ ] **Monthly**: Update dependencies, review access logs
- [ ] **Quarterly**: Rotate API keys, conduct security review
- [ ] **Annually**: Full security audit, update threat model

---

## Incident Response

### Security Incident Types

1. **Data Breach**: Unauthorized access to user data
2. **Injection Attack**: Successful SQL/XSS/command injection
3. **DoS Attack**: Service unavailability due to overload
4. **API Key Compromise**: Leaked or stolen API keys
5. **PII Leak**: Sensitive information exposed in logs/traces

### Incident Response Procedure

#### 1. Detection & Alerting

Monitor for:
- Unusual spike in moderation blocks
- Repeated rate limit violations from same IP
- Large number of error 400/500 responses
- Anomalous database queries
- Unexpected API usage patterns

#### 2. Containment

**Immediate Actions**:
```bash
# Disable affected user account
UPDATE users SET is_active = false WHERE id = 'affected_user_id';

# Revoke compromised API keys
# In .env or secrets manager, rotate:
OPENAI_API_KEY=new_rotated_key
LANGSMITH_API_KEY=new_rotated_key

# Block attacker IP at firewall/WAF level
iptables -A INPUT -s attacker_ip -j DROP

# Enable stricter rate limits temporarily
RATE_LIMIT_REQUESTS=5
RATE_LIMIT_PERIOD=60
```

#### 3. Investigation

**Collect Evidence**:
```bash
# Extract relevant logs
grep "attacker_ip" /var/log/app.log > incident_logs.txt

# Database audit
SELECT * FROM audit_log WHERE timestamp > 'incident_start_time';

# Check for data exfiltration
SELECT user_id, COUNT(*) FROM messages
WHERE created_at > 'incident_start_time'
GROUP BY user_id
ORDER BY COUNT(*) DESC;
```

#### 4. Eradication

- Patch vulnerabilities identified
- Update WAF/moderation rules to block similar attacks
- Rotate all potentially compromised credentials
- Update access controls and permissions

#### 5. Recovery

- Restore service with patches applied
- Monitor closely for recurrence
- Communicate with affected users (if data breach)

#### 6. Post-Incident Review

**Within 48 hours**, conduct review:
- **What happened?** Root cause analysis
- **How did we detect it?** Alert effectiveness
- **How did we respond?** Response time and effectiveness
- **What can we improve?** Action items for prevention

**Document findings** in `docs/incidents/YYYY-MM-DD-incident-report.md`.

---

## Security Testing

### Unit Tests

Run security-specific tests:

```bash
# All security tests
pytest backend/tests/test_pii_redaction.py -v
pytest backend/tests/test_input_moderation.py -v
pytest backend/tests/test_security_integration.py -v

# Specific test classes
pytest backend/tests/test_input_moderation.py::TestInjectionAttackHook -v
```

### Integration Tests

Test complete security flow:

```bash
# Test moderation in API endpoints
pytest backend/tests/api_integration/test_chat_basic.py -v -k moderation

# Test PII redaction in logs
pytest backend/tests/test_security_integration.py::TestPIIRedactionIntegration -v
```

### Penetration Testing

#### SQL Injection

Test with sqlmap:

```bash
sqlmap -u "http://localhost:8001/chat" \
    --method POST \
    --data '{"message":"test","session_id":"test"}' \
    --headers="Content-Type: application/json" \
    --batch
```

Expected: All attacks blocked by moderation.

#### XSS Testing

```bash
curl -X POST http://localhost:8001/chat \
    -H "Content-Type: application/json" \
    -d '{"message":"<script>alert(1)</script>","session_id":"test"}'
```

Expected: HTTP 400 with moderation error.

#### Rate Limiting

```bash
# Rapid requests to trigger rate limit
for i in {1..20}; do
    curl http://localhost:8001/status &
done
wait
```

Expected: HTTP 429 after limit reached.

### Automated Security Scanning

#### Dependency Vulnerabilities

```bash
# Install safety
pip install safety

# Scan dependencies
safety check --json

# Or use pip-audit
pip install pip-audit
pip-audit
```

#### OWASP ZAP Scan

```bash
# Install OWASP ZAP
# https://www.zaproxy.org/download/

# Run baseline scan
docker run -t owasp/zap2docker-stable \
    zap-baseline.py -t http://localhost:8001
```

### Continuous Security Testing

Add to CI pipeline (`.github/workflows/security.yml`):

```yaml
name: Security Scan

on: [push, pull_request]

jobs:
  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run safety check
        run: |
          pip install safety
          safety check
      - name: Run Bandit (Python security linter)
        run: |
          pip install bandit
          bandit -r backend/ -ll
```

---

## Additional Resources

- **OWASP Top 10**: https://owasp.org/www-project-top-ten/
- **NIST Cybersecurity Framework**: https://www.nist.gov/cyberframework
- **CWE Top 25**: https://cwe.mitre.org/top25/
- **GDPR Compliance**: https://gdpr.eu/

---

## Contact & Reporting

For security vulnerabilities, please report privately to:
- Email: security@yourcompany.com
- Do NOT create public GitHub issues for security bugs

We follow responsible disclosure and will acknowledge reports within 48 hours.

---

**Last Updated**: 2025-10-11
**Next Review**: 2026-01-11 (Quarterly)
