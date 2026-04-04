"""
Agent data — what the scanners pull from each platform.

Each agent has the full RegisteredAgent schema. Fields are filled based on
what that platform's API would realistically provide. Some agents come back
complete, some are sparse — the scanner just reports what it finds.

8 agents total:
- 3 from AWS (1 complete, 1 sparse rogue, 1 false positive — just a function)
- 2 from Azure (1 mostly complete, 1 shadow AI)
- 1 from GCP (complete but risky — indirect access)
- 2 from Salesforce (1 governed, 1 over-permissioned)
"""

AGENTS = [
    # ── AGENT 1: AWS Bedrock — complete, governed, clean ──
    {
        "agent_name": "hr-benefits-assistant",
        "platform": "aws",
        "description": "Answers employee questions about benefits, PTO policies, and open enrollment",
        "permissions": ["bedrock:InvokeModel", "s3:GetObject"],
        "data_access": ["acme-hr-docs", "acme-benefits-plans"],
        "invokers": ["All Employees (via HR Portal)"],
        "agent_type": "copilot",
        "data_sensitivity": "internal",
        "risk_score": "low",
        "shadow_ai": False,
        "owner": "Emily Davis",
        "backup_owner": "Diane Martinez",
        "department": "Human Resources",
        "ownership_confidence": "high",
        "raw_metadata": {
            "agent_id": "ABCD1234",
            "status": "ACTIVE",
            "foundation_model": "anthropic.claude-sonnet-4-20250514",
            "created_date": "2025-11-15",
            "knowledge_bases": ["hr-policy-kb", "benefits-docs-kb"],
            "guardrails": ["content-filter-v1", "pii-redaction-v1"],
            "iam_role": "arn:aws:iam::111111111111:role/bedrock-hr-assistant-role",
            "resource_policy_principals": [
                "arn:aws:iam::111111111111:role/hr-portal-role",
                "arn:aws:iam::111111111111:role/employee-self-service-role",
            ],
        },
    },

    # ── AGENT 2: AWS Lambda — rogue, shadow AI, sparse ──
    {
        "agent_name": None,
        "platform": "aws",
        "description": None,
        "permissions": ["s3:GetObject", "dynamodb:Query", "dynamodb:Scan"],
        "data_access": None,
        "invokers": None,
        "agent_type": None,
        "data_sensitivity": None,
        "risk_score": None,
        "shadow_ai": None,
        "owner": None,
        "backup_owner": None,
        "department": None,
        "ownership_confidence": None,
        "raw_metadata": {
            "function_name": "customer-churn-predictor",
            "function_arn": "arn:aws:lambda:us-east-1:333333333333:function:customer-churn-predictor",
            "runtime": "python3.11",
            "last_invoked": "2026-03-28",
            "memory_size": 512,
            "timeout": 300,
            "environment_variables_flagged": ["OPENAI_API_KEY"],
            "iam_role": "arn:aws:iam::333333333333:role/lambda-churn-role",
            "tags": {},
        },
    },

    # ── AGENT 3: AWS SageMaker — has some fields, missing ownership ──
    {
        "agent_name": "data-pipeline-processor",
        "platform": "aws",
        "description": "PII extraction pipeline processing customer data for insights",
        "permissions": ["s3:GetObject", "s3:PutObject", "dynamodb:Query", "dynamodb:PutItem", "kms:Decrypt"],
        "data_access": ["acme-customer-pii", "acme-transaction-records", "acme-ml-artifacts"],
        "invokers": ["Automated (EventBridge Schedule)"],
        "agent_type": "autonomous",
        "data_sensitivity": "restricted",
        "risk_score": "critical",
        "shadow_ai": False,
        "owner": None,
        "backup_owner": None,
        "department": None,
        "ownership_confidence": None,
        "raw_metadata": {
            "endpoint_name": "data-pipeline-processor",
            "endpoint_arn": "arn:aws:sagemaker:us-east-1:111111111111:endpoint/data-pipeline-processor",
            "model_name": "acme-pii-extraction-v2",
            "status": "InService",
            "created_date": "2025-09-20",
            "tags": {"team": "data-engineering", "project": "customer-insights"},
            "data_capture_enabled": False,
        },
    },

    # ── AGENT 4: AWS Lambda — FALSE POSITIVE, just a utility function ──
    {
        "agent_name": "pdf-thumbnail-generator",
        "platform": "aws",
        "description": "Generates thumbnail previews for uploaded PDFs",
        "permissions": ["s3:GetObject", "s3:PutObject"],
        "data_access": None,
        "invokers": None,
        "agent_type": None,
        "data_sensitivity": None,
        "risk_score": None,
        "shadow_ai": None,
        "owner": None,
        "backup_owner": None,
        "department": None,
        "ownership_confidence": None,
        "raw_metadata": {
            "function_name": "pdf-thumbnail-generator",
            "function_arn": "arn:aws:lambda:us-east-1:111111111111:function:pdf-thumbnail-generator",
            "runtime": "python3.11",
            "timeout": 30,
            "environment_variables_flagged": ["OPENAI_API_KEY"],
            "tags": {"team": "document-services"},
            "layers": ["Pillow-layer"],
            "note": "Has OPENAI_API_KEY but only uses it for a one-time OCR call — not an agent",
        },
    },

    # ── AGENT 5: Azure Copilot Studio — has ownership, missing classification ──
    {
        "agent_name": "it-helpdesk-copilot",
        "platform": "azure",
        "description": "Handles IT support tickets — password resets, software requests, VPN troubleshooting",
        "permissions": ["Azure AD SSO", "Teams access", "SharePoint access"],
        "data_access": [
            "SharePoint: IT Knowledge Base",
            "SharePoint: HR Employee Directory",
            "Dataverse: IT Ticket System",
            "Dataverse: HR Employee Records",
        ],
        "invokers": ["All Employees (via Teams)"],
        "agent_type": None,
        "data_sensitivity": None,
        "risk_score": None,
        "shadow_ai": None,
        "owner": "Maria Chen",
        "backup_owner": "James Wilson",
        "department": "Enterprise Applications",
        "ownership_confidence": "high",
        "raw_metadata": {
            "agent_id": "copilot-studio-001",
            "status": "Published",
            "created_by": "maria.chen@acme.com",
            "created_date": "2025-08-22",
            "channels": ["Teams", "SharePoint"],
            "ai_model": "GPT-4o (Azure OpenAI)",
            "content_moderation": True,
            "authentication": "Azure AD SSO",
        },
    },

    # ── AGENT 6: Azure Logic App — shadow AI, sparse ──
    {
        "agent_name": "contract-summarizer",
        "platform": "azure",
        "description": None,
        "permissions": ["SharePoint Legal site access", "Azure OpenAI Service access", "Outlook 365 access"],
        "data_access": ["SharePoint/Legal/Contracts", "SharePoint/Legal/Summaries"],
        "invokers": ["File upload trigger (any user with SharePoint/Legal/Contracts access)"],
        "agent_type": None,
        "data_sensitivity": None,
        "risk_score": None,
        "shadow_ai": None,
        "owner": None,
        "backup_owner": None,
        "department": None,
        "ownership_confidence": None,
        "raw_metadata": {
            "workflow_name": "contract-summarizer",
            "resource_id": "/subscriptions/sub-001/resourceGroups/rg-legal/providers/Microsoft.Logic/workflows/contract-summarizer",
            "status": "Enabled",
            "created_by": "unknown (service principal)",
            "created_date": "2026-02-01",
            "trigger": "When a file is uploaded to SharePoint/Legal/Contracts",
            "actions": [
                "Parse PDF",
                "Call Azure OpenAI (acme-gpt4o-prod) — summarize contract",
                "Write summary to SharePoint/Legal/Summaries",
            ],
        },
    },

    # ── AGENT 7: GCP Vertex AI — complete but risky (indirect access) ──
    {
        "agent_name": "customer-support-bot",
        "platform": "gcp",
        "description": "Helps support reps answer customer billing questions by querying account and transaction data",
        "permissions": ["bigquery.jobs.create", "bigquery.tables.getData", "storage.objects.get"],
        "data_access": [
            "BigQuery: billing.customer_accounts",
            "BigQuery: billing.transactions",
            "BigQuery: billing.payment_methods",
        ],
        "invokers": [
            "support-team@acme.com (50 members)",
            "support-leads@acme.com (5 members)",
        ],
        "agent_type": "copilot",
        "data_sensitivity": "restricted",
        "risk_score": "critical",
        "shadow_ai": False,
        "owner": "Jessica Taylor",
        "backup_owner": "Robert Chang",
        "department": "Customer Support",
        "ownership_confidence": "high",
        "raw_metadata": {
            "agent_id": "agent-vertex-001",
            "status": "ACTIVE",
            "model": "gemini-1.5-pro",
            "created_date": "2025-10-05",
            "service_account": "support-bot-sa@acme-analytics-prod.iam.gserviceaccount.com",
            "audit_logging": False,
        },
    },

    # ── AGENT 8: Salesforce Einstein — has ownership, over-permissioned ──
    {
        "agent_name": "case-routing-bot",
        "platform": "salesforce",
        "description": "Routes incoming support cases to the right team and auto-responds to common issues",
        "permissions": ["Case (Read/Write)", "Contact (Read/Write)", "Account (Read)"],
        "data_access": [
            "Case (Read/Write)",
            "Contact (Read/Write)",
            "Account (Read)",
            "Customer_Financial_Data__c (Read)",
            "Internal_Notes__c (Read/Write)",
        ],
        "invokers": ["Support Agent (45)", "Support Manager (8)", "System Administrator"],
        "agent_type": "autonomous",
        "data_sensitivity": "confidential",
        "risk_score": "high",
        "shadow_ai": None,
        "owner": "David Park",
        "backup_owner": "Amanda Foster",
        "department": "CRM & Sales Operations",
        "ownership_confidence": "high",
        "raw_metadata": {
            "bot_id": "0Xx5f000000XYZABC",
            "status": "Active",
            "created_by": "sarah.kim@acme.com",
            "created_date": "2025-07-10",
            "channels": ["Web Chat", "Email-to-Case"],
            "einstein_model": "Einstein GPT",
            "interaction_logging": False,
        },
    },
]
