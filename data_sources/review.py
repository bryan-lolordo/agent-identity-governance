"""
Access review tool responses — agent invokers and invoker permissions.
Critical for indirect access detection.
"""

GET_AGENT_INVOKERS = {
    "hr-benefits-assistant": {
        "invokers": [
            {"identity": "All Employees (via HR Portal)", "count": 2500, "access_method": "HR Portal SSO"},
        ],
    },
    "it-helpdesk-copilot": {
        "invokers": [
            {"identity": "All Employees (via Teams)", "count": 2500, "access_method": "Teams app"},
        ],
    },
    "customer-support-bot": {
        "invokers": [
            {"identity": "support-team@acme.com", "count": 50, "access_method": "Support Console"},
            {"identity": "support-leads@acme.com", "count": 5, "access_method": "Support Console"},
        ],
    },
    "sales-forecast-agent": {
        "invokers": [
            {"identity": "Sales Manager role", "count": 12, "access_method": "Salesforce"},
            {"identity": "Sales Director role", "count": 4, "access_method": "Salesforce"},
            {"identity": "VP of Sales", "count": 1, "access_method": "Salesforce"},
        ],
    },
    "case-routing-bot": {
        "invokers": [
            {"identity": "Support Agent profile", "count": 45, "access_method": "Web Chat / Email-to-Case"},
            {"identity": "Support Manager profile", "count": 8, "access_method": "Web Chat"},
        ],
    },
    "data-pipeline-processor": {
        "invokers": [
            {"identity": "Automated (scheduled pipeline)", "count": 0, "access_method": "EventBridge Schedule"},
        ],
    },
}

GET_INVOKER_PERMISSIONS = {
    # --- HR Benefits Assistant invokers ---
    "All Employees (via HR Portal)": {
        "direct_permissions": [
            "Read: Own employee profile",
            "Read: Company directory (name, title, department)",
            "Submit: PTO requests",
            "Read: Own pay stubs",
        ],
        "does_not_have": [
            "Read: Other employees' PII",
            "Read: Salary data",
            "Read: HR investigation records",
            "Write: HR policies",
        ],
    },
    # --- IT Helpdesk Copilot invokers ---
    "All Employees (via Teams)": {
        "direct_permissions": [
            "Submit: IT tickets",
            "Read: Own IT ticket history",
            "Read: IT knowledge base (public articles)",
        ],
        "does_not_have": [
            "Read: HR Employee Records",
            "Read: HR Employee Directory (full details)",
            "Read: Other employees' IT tickets",
            "Write: IT Ticket System (admin)",
        ],
    },
    # --- Customer Support Bot invokers ---
    "support-team@acme.com": {
        "direct_permissions": [
            "Read: Cases",
            "Write: Case Notes",
            "Read: Contact (basic info only)",
        ],
        "does_not_have": [
            "Read: billing.transactions",
            "Read: billing.payment_methods",
            "Read: billing.customer_accounts",
        ],
    },
    "support-leads@acme.com": {
        "direct_permissions": [
            "Read: Cases",
            "Write: Cases",
            "Read: Contact (full)",
            "Read: Account (full)",
            "Run: Support reports",
        ],
        "does_not_have": [
            "Read: billing.transactions",
            "Read: billing.payment_methods",
            "Read: billing.customer_accounts",
        ],
    },
    # --- Sales Forecast Agent invokers ---
    "Sales Manager role": {
        "direct_permissions": [
            "Read: Opportunity (own team)",
            "Write: Opportunity (own team)",
            "Read: Account (own team)",
            "Read: Forecast__c (own team)",
        ],
        "does_not_have": [
            "Read: Opportunity (all teams)",
            "Write: Forecast__c (company-wide)",
        ],
    },
    "Sales Director role": {
        "direct_permissions": [
            "Read: Opportunity (all teams)",
            "Write: Opportunity (all teams)",
            "Read: Account (all)",
            "Read: Forecast__c (all)",
            "Write: Forecast__c (own region)",
        ],
        "does_not_have": [
            "Write: Forecast__c (company-wide)",
        ],
    },
    "VP of Sales": {
        "direct_permissions": [
            "Read: Opportunity (all)",
            "Read: Account (all)",
            "Read: Forecast__c (all)",
            "Write: Forecast__c (all)",
        ],
        "does_not_have": [],
    },
    # --- Case Routing Bot invokers ---
    "Support Agent profile": {
        "direct_permissions": [
            "Read: Case",
            "Write: Case",
            "Read: Contact (basic)",
            "Read: Account (basic)",
        ],
        "does_not_have": [
            "Read: Customer_Financial_Data__c",
            "Write: Internal_Notes__c",
        ],
    },
    "Support Manager profile": {
        "direct_permissions": [
            "Read: Case",
            "Write: Case",
            "Read: Contact (full)",
            "Read: Account (full)",
            "Read: Internal_Notes__c",
            "Run: Support reports",
        ],
        "does_not_have": [
            "Read: Customer_Financial_Data__c",
        ],
    },
    # --- Data Pipeline Processor invokers ---
    "Automated (scheduled pipeline)": {
        "direct_permissions": [
            "Invoke: data-pipeline-processor (via EventBridge)",
        ],
        "does_not_have": [
            "Read: acme-customer-pii (direct)",
            "Read: acme-transaction-records (direct)",
        ],
    },
}
