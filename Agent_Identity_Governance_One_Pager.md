+-----------------------------------------------------------------------+
| **Agent Identity Governance System**                                  |
|                                                                       |
| *Bryan LoLordo · Design decisions mapped to SailPoint products and    |
| use cases*                                                            |
+-----------------------------------------------------------------------+

I built a two-graph LangGraph system that replicates the governance
lifecycle SailPoint applies to human identities --- extended to AI
agents. Below is how each design decision maps to SailPoint\'s products
and the IAM concepts they address.

**SailPoint Product → What My System Replicates**

  ------------------------ ----------------------------------------------
  **SailPoint product**    **What my system does**

  **SARAH**                Scanners flag unsanctioned agents --- Lambda
                           functions with personal API keys, Logic Apps
                           created by unknown service principals deployed
                           outside corporate IT with no owner and no
                           tags. 

  **Agent Identity         Full agent lifecycle: cross-platform
  Security (AIS)**         discovery, unique identity registration
                           (AIS-00001\...), LLM enrichment for ownership
                           and classification, deterministic sanity checks
                           validating scanner data before trusting it,
                           per-field critique loop ensuring enrichment
                           quality, and policy-driven access certification
                           across 8 security policies.

  **Data Access Security   Permission reviewers flag agents with access
  (DAS)**                  beyond what their function requires --- the
                           same over-permission reporting DAS provides at
                           the data layer.

  **Observability and      Indirect access reviewer traces human → agent
  Insights**               → permission chains. Surfaces when humans gain
                           elevated access by invoking agents they don\'t
                           have direct access to.

  **Harbor Pilot**         MCP server exposes the governance registry via
                           natural language --- run certification
                           queries, get governance status, generate
                           CISO-ready reports conversationally.
  ------------------------ ----------------------------------------------

**IAM Concept → Where It Lives in the System**

  ------------------ ---------------------- ---------------------------------
  **IAM concept**    **Where it lives**     **Example from the system**

  **NHI Discovery**  Graph 1 --- parallel   *Discovers agents across Bedrock,
                     platform scanners      Copilot Studio, Vertex AI,
                                            Agentforce, Lambda in parallel*

  **Shadow AI        shadow_ai field +      *Lambda with OPENAI_API_KEY, no
  detection**        Policy 4               owner, no tags, no deployment
                                            record --- flagged for 48hr
                                            remediation*

  **Ownership        owner + backup_owner + *Every agent gets a named human
  accountability**   Policy 2               owner. No orphaned accounts.
                                            Someone is always accountable.*

  **Least            Permission reviewers   *case-routing-bot has
  privilege**        in Graph 2             Customer_Financial_Data\_\_c
                                            (Read) --- not needed for ticket
                                            routing, flagged as excessive.*

  **Indirect access  Indirect access        *50 support reps gain billing
  / privilege        reviewer               data access by invoking
  escalation**                              customer-support-bot --- none
                                            have that access directly.*

  **Access           Graph 2 --- full       *Every agent, every entitlement
  certification**    certification campaign reviewed against 8 policies.
                                            Produces certify / certify with
                                            exceptions / do not certify.*
  ------------------ ---------------------- ---------------------------------

**The Three Exposure Types --- How the System Catches Each One**

  -------- --------------------- -----------------------------------------------
  **\#**   **Exposure type**     **How my system catches it**

  **1**    **Over-permissioned   Scanners discover broad permissions →
           credentials**         enrichment classifies data sensitivity →
                                 permission reviewers flag entitlements beyond
                                 what the agent\'s function requires. Example:
                                 case-routing-bot has financial data read access
                                 it doesn\'t need for ticket routing.

  **2**    **Inherited user      Indirect access reviewer traces human → agent →
           credentials /         permission chains. Flags when humans gain
           indirect access**     elevated permissions by invoking agents.
                                 Example: 50 support reps gain access to
                                 billing.transactions by invoking
                                 customer-support-bot --- none have that access
                                 directly.

  **3**    **Orphaned            Ownership assignment ensures every agent has an
           credentials**         accountable human. Shadow AI detection finds
                                 agents with no owner and no deployment
                                 record. Example:
                                 customer-churn-predictor --- unnamed Lambda,
                                 personal OPENAI_API_KEY, no owner, no tags.
  -------- --------------------- -----------------------------------------------

**Technical stack:** LangGraph (dynamic orchestration, Send API fan-out)
· Python (deterministic gap analysis, sanity checks on scanner data,
per-field critique loop, dedup) · MCP server (natural language
governance queries)
