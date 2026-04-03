"""
Enrichment tool responses — agent inventory, deployment records, data source mappings.
"""

CHECK_DATA_SOURCES = {
    "s3:GetObject->acme-customer-pii": {
        "data_source": "acme-customer-pii",
        "data_type": "Customer PII (names, SSNs, addresses)",
        "sensitivity": "restricted",
    },
    "s3:GetObject->acme-transaction-records": {
        "data_source": "acme-transaction-records",
        "data_type": "Financial transactions",
        "sensitivity": "confidential",
    },
    "s3:GetObject->acme-hr-docs": {
        "data_source": "acme-hr-docs",
        "data_type": "HR policies and benefits documentation",
        "sensitivity": "internal",
    },
    "bigquery->billing.customer_accounts": {
        "data_source": "billing.customer_accounts",
        "data_type": "Customer account details and billing info",
        "sensitivity": "confidential",
    },
    "bigquery->billing.transactions": {
        "data_source": "billing.transactions",
        "data_type": "Payment transactions",
        "sensitivity": "confidential",
    },
    "bigquery->billing.payment_methods": {
        "data_source": "billing.payment_methods",
        "data_type": "Credit card and bank account info",
        "sensitivity": "restricted",
    },
}

CHECK_AGENT_INVENTORY = {
    "known_agents": [
        {"name": "hr-benefits-assistant", "platform": "aws", "registered_date": "2025-11-20"},
        {"name": "it-helpdesk-copilot", "platform": "azure", "registered_date": "2025-09-01"},
        {"name": "customer-support-bot", "platform": "gcp", "registered_date": "2025-10-10"},
        {"name": "sales-forecast-agent", "platform": "salesforce", "registered_date": "2025-12-05"},
    ],
}

CHECK_DEPLOYMENT_RECORDS = {
    "approved_deployments": [
        {"name": "hr-benefits-assistant", "change_ticket": "CHG-2025-0842", "approved_by": "rachel.torres@acme.com"},
        {"name": "it-helpdesk-copilot", "change_ticket": "CHG-2025-0651", "approved_by": "james.wilson@acme.com"},
        {"name": "customer-support-bot", "change_ticket": "CHG-2025-0923", "approved_by": "michael.brown@acme.com"},
        {"name": "sales-forecast-agent", "change_ticket": "CHG-2025-1104", "approved_by": "amanda.foster@acme.com"},
        {"name": "data-pipeline-processor", "change_ticket": "CHG-2025-0715", "approved_by": "rachel.torres@acme.com"},
    ],
}
