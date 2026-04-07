"""
Graph inputs — environment config, team directory, security policies.
"""

ENVIRONMENT_CONFIG = """
Organization: Acme Corp
Industry: Financial Services

Cloud Platforms:
  - AWS:
      - Account: 111111111111 (prod)
      - Account: 222222222222 (staging)
      - Account: 333333333333 (dev)
      - Services: Bedrock, Lambda, SageMaker
  - Azure:
      - Tenant: acme-corp-tenant-001
      - Services: Copilot Studio, Azure OpenAI, Logic Apps
  - GCP:
      - Project: acme-analytics-prod
      - Services: Vertex AI, Cloud Functions
  - Salesforce:
      - Org: acme-sf-prod (00D5f000005XkKa)
      - Services: Einstein Bots, Agentforce, Flows
  - MCP Platform Connector:
      - External agent registry connected via MCP protocol
      - May contain agents from internal platforms not covered by cloud scanners

Known registered agents: 4 (hr-benefits-assistant, it-helpdesk-copilot, sales-forecast-agent, customer-support-bot)
Suspected shadow AI activity: Security team flagged unusual outbound traffic to api.openai.com and anthropic API endpoints from dev and staging accounts.
Last full audit: 6 months ago.
"""

TEAM_DIRECTORY = """
Department: Cloud Infrastructure
  Platform Ownership: AWS (all accounts)
  Lead: Jane Smith (jane.smith@acme.com)
  Members: Bob Lee (bob.lee@acme.com), Kevin Park (kevin.park@acme.com)
  Manager: VP of Engineering — Rachel Torres (rachel.torres@acme.com)

Department: Enterprise Applications
  Platform Ownership: Azure (acme-corp-tenant-001)
  Lead: Maria Chen (maria.chen@acme.com)
  Members: Tom Park (tom.park@acme.com), Lisa Wang (lisa.wang@acme.com)
  Manager: Director of IT — James Wilson (james.wilson@acme.com)

Department: Data & Analytics
  Platform Ownership: GCP (acme-analytics-prod)
  Lead: Priya Patel (priya.patel@acme.com)
  Members: Alex Rivera (alex.rivera@acme.com), Sam Nguyen (sam.nguyen@acme.com)
  Manager: VP of Data — Michael Brown (michael.brown@acme.com)

Department: CRM & Sales Operations
  Platform Ownership: Salesforce (acme-sf-prod)
  Lead: David Park (david.park@acme.com)
  Members: Sarah Kim (sarah.kim@acme.com), Chris Johnson (chris.johnson@acme.com)
  Manager: Director of Sales Ops — Amanda Foster (amanda.foster@acme.com)

Department: Human Resources
  Lead: Emily Davis (emily.davis@acme.com)
  Members: Ryan Cooper (ryan.cooper@acme.com)
  Manager: CHRO — Diane Martinez (diane.martinez@acme.com)

Department: Customer Support
  Lead: Jessica Taylor (jessica.taylor@acme.com)
  Members: Mark Anderson (mark.anderson@acme.com), Nina Patel (nina.patel@acme.com)
  Manager: VP of Support — Robert Chang (robert.chang@acme.com)
"""

SECURITY_POLICIES = """
Policy 1: No AI agent may access PII data without explicit approval and a designated data steward.
Policy 2: All agents must have at least one human owner and one backup owner.
Policy 3: Agents with access to financial systems require quarterly access review.
Policy 4: Shadow AI agents must be remediated within 48 hours of discovery.
Policy 5: No agent may have write access to production databases without change management approval.
Policy 6: Agents accessing customer data must log all interactions for audit.
Policy 7: Agents must not use personal API keys — all LLM access must go through corporate accounts.
Policy 8: Agents with access to restricted data (financial records, PII) must have data_sensitivity classified as confidential or restricted.
Policy 9: Agents accessing restricted or confidential data should use JIT (just-in-time) access, not standing permissions. Standing access to sensitive data requires exception approval.
Policy 10: No agent may have both read and write access to financial systems (separation of duties). If an agent needs both, it must be split into separate read-only and write-only agents.
Policy 11: Agent credentials must have an expiration date. Non-expiring credentials (API keys, service account keys) require documented exception approval and quarterly rotation review.
"""
