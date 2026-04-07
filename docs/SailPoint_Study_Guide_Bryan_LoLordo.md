**SailPoint**

Interview Study Guide

*Advisory Solutions Consultant --- Agentic AI*

Bryan LoLordo \| April 2026

  -----------------------------------------------------------------------
  **01 Your Story --- The Bridge Narrative**

  -----------------------------------------------------------------------

**The core positioning**

> *You are not an IAM expert who learned AI. You are an agentic AI
> engineer who understands why identity governance matters. That is a
> rarer and more valuable profile for this role.*

**Your hybrid background --- lead with this**

-   3 years software sales (BDR at Sprout Social, AE at Syndigo) --- ran
    full sales cycles, closed enterprise deals including a \$872K 3-year
    contract

-   Transitioned into AI engineering via UC Berkeley Data Science
    program

-   Now AI Engineer at Myridius --- 60% presales, 40% delivery --- the
    exact motion this role requires

-   Certifications: Microsoft Azure AI Engineer Associate, Databricks
    Generative AI Engineer Associate

**The transition story --- say it this way**

> *\"I spent my career on the sales side demoing products I wanted to be
> building. I went back to school, made the transition, and landed in a
> hybrid consulting role where I could contribute on day one because I
> still lead with business value and outcomes. The thing that made it
> possible is that I never stopped being customer-facing --- I just
> added the technical depth.\"*

**Why this role specifically --- say it this way**

> *\"What stuck with me after speaking with Amanda is that this is
> uncharted territory. SailPoint is entering a new market. I\'ve watched
> in my daily client work how people are spinning up agents without
> thinking about what those agents can access --- and nobody has a good
> answer for it yet. That\'s the problem I want to be building solutions
> for.\"*

**What to never overstate**

-   Do not claim deep IAM expertise --- you don\'t have it and Matt and
    Brad will know

-   Do not claim 7+ years of enterprise sales --- it\'s closer to 3
    years commercial AE

-   Do not imply the Bedrock production system was your solo build ---
    it was a team of 4

-   Do not say you \'built\' MCP if the context implies a full server
    from scratch --- you built MCP-compatible tools and configured MCP
    servers

**What to always lead with**

-   You\'ve been solving the retrieval layer of the identity problem
    without the vocabulary for the identity layer underneath it

-   Building the Ross demo overnight after the Amanda call --- that\'s
    the builder mindset they\'re hiring for

-   19,000+ monthly interactions on a production agentic system ---
    you\'ve operated agents at scale

-   10+ RAG POCs across AWS, Azure, and Databricks --- you know what
    customers ask during discovery

  -----------------------------------------------------------------------
  **02 SailPoint --- Company, Products, and Market**

  -----------------------------------------------------------------------

**One-line company pitch**

> *\"SailPoint governs every identity --- human, machine, and agent ---
> in one unified platform. Identity isn\'t just where AI security
> starts, it\'s where it\'s enforced.\"*

**Core products**

  --------------------- -------------------------------------------------
  **Identity Security   The main platform. Unified governance for human,
  Cloud**               non-employee, machine, and agent identities.
                        AI/ML baked in since 2017.

  **Agent Identity      Launched October 2025. \~50 customers, targeting
  Security (AIS)**      1,000 in 2 years. Governs full lifecycle of AI
                        agents. Discovers agents across AWS, Azure, GCP,
                        Salesforce, Copilot Studio, Databricks, Bedrock,
                        Vertex AI, Agentforce, ServiceNow, Snowflake.

  **Machine Identity    Same governance model as AIS but for service
  Security**            accounts, bots, and RPA --- NHIs that are not
                        agents.

  **Harbor Pilot**      SailPoint\'s own internal AI agent suite. Natural
                        language interface for identity teams. Available
                        on Business and Business Plus tiers.

  **SARAH**             Shadow AI Remediation tool. Discovers
                        unsanctioned agents spun up outside corporate IT.
                        This is what you demo first to \'bait the hook\'
                        before showing governance.

  **Data Access         Governs what data identities can reach --- down
  Security (DAS)**      to files, rows, and columns. Includes
                        over-permission reporting showing when agents
                        grant access beyond user intent.

  **Observability and   Graph-based intelligence mapping identity
  Insights**            relationships and access paths. Visualizes
                        humans, machines, and agents and all their
                        access.
  --------------------- -------------------------------------------------

**The demo motion Ross described**

This is the exact POC sequence you will run with customers:

1.  Use SARAH to discover and enumerate all agents including shadow AI

2.  Show what ungoverned agents look like --- excessive permissions, no
    owners, no audit trail

3.  Show how AIS governs them --- registration, ownership, access
    certification, policy enforcement

4.  Hand the keys off so customers can run the program themselves

5.  Come back when they want to expand to additional SKUs

**Competitive landscape**

-   Direct competitors: Okta, Saviynt

-   Key differentiator: SailPoint does not do SSO or MFA --- they govern
    what you already have access to, enforce compliance, and create
    audit trails

-   Amanda\'s framing: \"They do what we do. We just don\'t do what they
    do.\"

-   SailPoint is the #1 IGA tool in the market --- identity governance
    is their home turf, now extended to agents

**Key stats --- drop these naturally**

-   80% of technology leaders say their agents have taken unintended
    actions like accessing or sharing wrong data

-   AI agents can make over 1 million decisions per hour ---
    exponentially beyond any human review cycle

-   AIS launched October 2025, 50 customers, targeting 1,000 in 2 years

-   SailPoint has used AI/ML in their platform since 2017

  -----------------------------------------------------------------------
  **03 IAM Concepts --- Definitions and Context**

  -----------------------------------------------------------------------

**Core terms --- know these cold**

  --------------------- -------------------------------------------------
  **IGA**               Identity Governance and Administration. Defining,
                        enforcing, and auditing who has access to what
                        across the enterprise. SailPoint\'s core
                        competency for 15+ years on the human identity
                        side, now extending to agents.

  **NHI**               Non-Human Identity. Any identity that is not a
                        human --- service accounts, API keys, OAuth
                        tokens, bots, RPA, AI agents. NHIs vastly
                        outnumber human identities in most enterprises
                        and are largely ungoverned.

  **JIT access**        Just-in-Time access. Agent requests elevated
                        access only when needed for a specific task, for
                        a limited time window, then it is automatically
                        revoked. Eliminates standing permissions.

  **Least privilege**   Agents should only have access to the minimum
                        resources needed to complete their specific task.
                        Nothing more.

  **Zero standing       The more aggressive version of least privilege.
  privilege**           No persistent permissions at all --- everything
                        is granted JIT and revoked immediately after the
                        task completes.

  **Access              Periodic reviews where human owners confirm an
  certification**       agent\'s access is still appropriate. Think of it
                        as an audit cycle for identities.

  **Lifecycle           Governing identities from creation through
  management**          retirement. Provisioning, reviewing, and
                        deprovisioning access as agents are created,
                        change scope, or are decommissioned.

  **Separation of       No single agent or identity should have access to
  duties**              both initiate and approve a sensitive action.
                        Prevents fraud and unintended escalation.

  **Orphaned account**  An agent identity that exists but has no active
                        owner, no review cycle, and often excessive
                        permissions. A primary attack surface.

  **Entitlement**       A specific permission or access right granted to
                        an identity. Agents accumulate entitlements over
                        time, often without anyone tracking them.

  **Blast radius**      If an agent is compromised, how much damage can
                        it do based on its current permissions. Governing
                        access limits blast radius.

  **Workload identity** How a running process proves who it is to another
                        system. SPIFFE/SPIRE is the framework --- agents
                        get cryptographically verifiable identities
                        rather than static API keys.

  **Ownership**         Every agent must have a named human owner
                        accountable for its access decisions, access
                        certification reviews, and decommission. Without
                        ownership there is no accountability.
  --------------------- -------------------------------------------------

**The agent identity lifecycle --- five stages**

Know all five stages. Every POC you build maps to this sequence.

  --------------------- -------------------------------------------------
  **1. Discovery**      Find all agents across AWS, Azure, GCP,
                        Salesforce, including shadow deployments outside
                        corporate IT. This is what SARAH does.

  **2. Registration**   Give each agent a unique identity enriched with
                        business context --- owner, department, what it
                        accesses, what tools it can invoke.

  **3. Governance**     Enforce access policies, certify access
                        regularly, flag excessive permissions and policy
                        violations.

  **4. Monitoring**     Real-time behavioral monitoring, anomaly
                        detection, detect when agents take unintended
                        actions.

  **5. Retirement**     When an agent is decommissioned, revoke all
                        credentials and access immediately. No orphaned
                        accounts.
  --------------------- -------------------------------------------------

**Why static RBAC breaks for agents**

> *RBAC was designed for humans with stable roles. Agents are dynamic
> --- they have constantly shifting access needs that a static role
> cannot anticipate. This is the foundational argument for why identity
> governance for agents requires a different approach.*

-   A human analyst has a defined role, periodic access reviews, and a
    manager who can explain why they have access

-   An agent doing research one minute and writing to a database the
    next needs access policies that flex with its task

-   Agents are created programmatically, often outside IT processes ---
    no formal onboarding, no assigned owner, no review cycle

-   Result: agents accumulate excessive permissions over time with no
    audit trail and no accountability

  -----------------------------------------------------------------------
  **04 The Three Exposure Types**

  -----------------------------------------------------------------------

**Exposure 1 --- Over-permissioned credentials**

**What it is**

The agent needs an API key to do its job. The developer grabs a service
account with broad permissions or creates a new one with more access
than needed. The agent now has standing permissions that never expire,
access beyond what its task requires, and no owner reviewing whether
those permissions are still appropriate.

**The customer pain point**

> *\"An agent that should only access product documentation has a
> credential that can reach HR records, finance data, and legal docs ---
> because nobody scoped the key when they set it up.\"*

**The SailPoint fix**

-   Scoped credentials --- agent gets access only to the resources its
    specific task requires

-   Least privilege enforced at the identity layer, not just the
    retrieval layer

-   Access certification ensures permissions are reviewed and
    right-sized regularly

**How your Azure AI Search demo shows this**

-   Ungoverned panel: broad API key, no filter, HR compensation bands
    and M&A targets surface

-   Governed panel: scoped identity with security_group filter, only
    product docs returned

-   Same index, same query, same documents --- the credential is the
    only difference

**Exposure 2 --- Inherited user credentials**

**What it is**

An agent runs on behalf of a human user using that user\'s credentials
and entitlements. The user is a finance director with broad system
access. The agent now acts autonomously at machine speed with the
finance director\'s full permissions --- reading, writing, and calling
APIs across every system that person can touch.

**The customer pain point**

> *\"A well-intentioned employee spins up an agent locally using their
> own credentials. That agent now has everything they have --- payroll,
> budget databases, vendor contracts, executive reports --- operating
> autonomously with no human watching.\"*

**The SailPoint fix**

-   Agent gets its own dedicated identity --- not the user\'s

-   JIT access: agent requests what it needs for this specific task,
    access expires when task is done

-   Agent\'s blast radius is scoped to the task, not to the human who
    triggered it

**Exposure 3 --- Orphaned credentials**

**What it is**

The agent is decommissioned --- the project ends, the team moves on. But
the API key, service account, and OAuth token are never revoked. Those
credentials sit live in the system indefinitely. Any attacker who finds
them can impersonate the agent and access every system it could reach.

**The customer pain point**

> *\"The agent is gone but its API key is still valid. Nobody knows it
> exists. Nobody is reviewing it. And it still has access to everything
> it ever had access to.\"*

**The SailPoint fix**

-   Lifecycle management: when an agent is retired, all credentials are
    automatically revoked

-   Ownership ensures there is a human accountable for initiating
    decommission

-   No orphaned accounts --- every credential tied to an active,
    governed identity

  -----------------------------------------------------------------------
  **05 Retrieval Layer vs Identity Layer**

  -----------------------------------------------------------------------

**The core distinction**

  --------------------- -------------------------------------------------
  **Retrieval layer**   What the agent can return to the user. Controlled
                        by RBAC filters, chunking strategy, embedding
                        scope, and search filters applied at query time.
                        This is where your RAG POC experience lives.

  **Identity layer**    What the agent is allowed to touch at all.
                        Controlled by the credential it holds, the
                        permissions attached to that credential, and the
                        governance policies enforced on its identity.
                        This is what SailPoint governs.
  --------------------- -------------------------------------------------

> *The retrieval layer assumes the credential already has appropriate
> access. The identity layer governs whether that assumption is true.
> Without the identity layer, your RBAC controls are working correctly
> but the agent\'s credential already has access to everything before
> RBAC even runs.*

**The one line that explains it**

> *\"An agent\'s capabilities are defined by its access. Without
> governing the identity behind the agent, you don\'t control the AI.\"
> --- SailPoint*

**How to say this in an interview**

> *\"In my RAG POCs I enforced access-aware retrieval --- scoping what
> agents could surface based on who was asking. What I didn\'t have was
> governance at the identity layer --- the credential the agent used was
> still broad, I wasn\'t managing agent lifecycle formally, and I
> wasn\'t doing access certification reviews. Building this demo is what
> crystallized that gap for me. I can build the retrieval controls, but
> SailPoint closes the layer underneath that I was leaving
> ungoverned.\"*

**The Azure AI Search demo in one sentence**

Same index, same query, same documents --- the only difference is
whether the agent\'s credential is scoped. The filter is one line of
code. The problem at enterprise scale is that nobody is enforcing it
consistently across every agent, and SailPoint is the platform that
does.

  -----------------------------------------------------------------------
  **06 Your Projects Mapped to SailPoint Language**

  -----------------------------------------------------------------------

**Scoutly / BSA production system --- AWS Bedrock**

**What you built**

-   Multi-agent system on AWS Bedrock (Lambda, S3) --- 19,000+ monthly
    interactions

-   Co-architected merit badge module --- 2 of 4 agents, IaC with
    CloudFormation, CI/CD with Jenkins

-   Metadata-enriched indexing strategy improved retrieval accuracy from
    75% to 95%

**How to frame in SailPoint language**

-   IAM execution roles per agent --- each Lambda ran under a scoped
    execution role. The merit badge agent could only access merit badge
    content in S3, not registration pipeline data.

-   S3 bucket policies enforced resource-level access control ---
    governed what each agent could read and write at the storage layer

-   CloudFormation codified access policies --- every permission was
    version-controlled and auditable. Infrastructure-as-code for
    identity governance.

-   Co-ownership of the merit badge module --- you and one other
    engineer were explicitly accountable for what that agent did. That
    is ownership in practice.

-   19,000 monthly interactions --- at that scale any misconfigured
    permission is a live exposure, not a theoretical risk. You operated
    production agent security.

**RAG POCs --- Azure AI Search, Amazon Q, Databricks**

**What you built**

-   10+ RAG POCs across three platforms --- low code through fully
    custom implementations

-   RBAC and least privilege controls to restrict retrieval by user role

-   PII guardrails demo scoping data access based on compliance
    requirements

**How to frame in SailPoint language**

-   Access-aware retrieval --- agent only surfaced content the
    requesting identity was authorized to see. This is data access
    governance at the retrieval layer.

-   PII guardrails = runtime policy enforcement. You enforced a data
    access policy automatically without human intervention --- same
    principle as SailPoint\'s governance framework.

-   Amazon Q Business respects underlying AWS IAM permissions --- you
    were implementing identity-aware retrieval where the agent\'s access
    was bounded by the requesting user\'s IAM role.

-   Gap you can acknowledge: the credential itself was still broad.
    SailPoint closes the layer underneath.

**AI Agent Observatory**

**What you built**

-   LLM observability platform tracking 85+ fields per call,
    MCP-compatible

-   Intelligent model routing, semantic caching, A/B testing,
    optimization story tracking

**How to frame in SailPoint language**

-   Behavioral audit layer --- 85+ fields per interaction is a
    comprehensive audit trail. In IAM terms an audit trail is
    non-negotiable for compliance.

-   MCP-compatible means queryable via natural language --- same
    architecture as Harbor Pilot, SailPoint\'s conversational identity
    management interface

-   Model routing = capability-level governance --- deciding which model
    handles which request is a form of access control

**The Ross demo --- Agent discovery and governance system**

**What you built --- overnight after the Amanda call**

-   Agentic workflow discovering agents across AWS, Azure, Salesforce,
    GCP endpoints

-   Unique ID registration with enrichment agents filling in missing
    criteria

-   Self-correcting LangGraph loop validating enrichment quality

-   Excessive permissions flagging and policy violation detection

-   MCP server for natural language governance queries and executive
    summary generation

**How it maps to SailPoint\'s AIS product**

  --------------------- -------------------------------------------------
  **Your discovery      SailPoint\'s automated agent aggregation from
  layer**               AWS, Azure, GCP, Salesforce

  **Your unique ID      SailPoint\'s AIS identity registration with full
  tagging**             business context

  **Your enrichment     SailPoint\'s context enrichment and ownership
  agents**              assignment

  **Your                SailPoint\'s access certification and policy
  self-correcting       enforcement
  loop**                

  **Your permissions    SailPoint\'s over-permission reporting via Data
  flagging**            Access Security

  **Your MCP server**   SailPoint\'s Harbor Pilot for conversational
                        identity management

  **Your executive      SailPoint\'s governance reporting for CISOs
  summary**             
  --------------------- -------------------------------------------------

  -----------------------------------------------------------------------
  **07 Anticipated Interview Questions + Answer Frameworks**

  -----------------------------------------------------------------------

**For Matt Sangman --- Field CTO (most technical)**

**\"Walk me through how you think about retrieval security in a RAG
system.\"**

> *Lead with the two-layer distinction. Start with retrieval, then
> acknowledge the identity layer gap and how SailPoint closes it.*

-   Retrieval layer: RBAC filters, chunking scope, metadata filtering
    --- what the agent can return to the user

-   Identity layer: what credential the agent holds, what that
    credential is allowed to touch before retrieval even runs

-   My RAG POCs enforced the retrieval layer --- scoped what surfaced
    based on role. The gap was the credential itself was still broad.

-   Show the Azure demo: same index, same query --- the only difference
    is the filter applied based on the agent\'s identity scope

**\"How would you architect an agent that needs to access multiple
enterprise systems securely?\"**

> *This is a JIT + least privilege + lifecycle question. Speak to each
> one.*

-   Dedicated identity per agent --- not a shared service account, not
    inherited user credentials

-   JIT access: agent requests a scoped token for the specific task,
    token expires on completion

-   Separate execution roles per system the agent touches --- S3
    read-only for content, API gateway for external calls

-   Audit trail on every action --- what was accessed, when, under what
    credential

-   Ownership assignment at creation so someone is accountable for
    reviewing and decommissioning

**\"What\'s your experience with LangGraph and what patterns have you
used?\"**

-   Scoutly: multi-agent orchestration on Bedrock --- tool calling,
    conditional routing, self-correction

-   Code Review Crew: AutoGen group chat/supervisor pattern plus
    LangGraph state machine for autonomous fixing

-   SQL Query Agent: self-correcting NL-to-SQL with iterative refinement
    loops

-   Ross demo: LangGraph state machine for agent discovery, enrichment,
    and governance validation --- repurposed the framework from prior
    work

**For Brad Wheat --- Senior team member**

**\"Tell me about a POC that didn\'t go as planned and what you
learned.\"**

> *Be specific and honest. Show you learn from delivery experience.*

-   Scoutly: after go-live client asked how to make it cheaper and
    faster --- 12 second response times were a problem

-   Led me to explore caching strategies and built the Observatory to
    measure optimization impact

-   Got 30% improvement in latency and cost reduction --- and the
    Observatory became a reusable asset for future client conversations

-   Lesson: presales POC quality is judged by what happens after
    go-live, not just at demo time

**\"How do you think about the difference between a POC that wins a deal
and one that actually gets adopted?\"**

-   Ross said it directly: the goal is for customers to run their own
    program and come back when they want to evolve it

-   POC needs to show the art of the possible but also show what running
    it looks like --- not just the demo moment

-   In my delivery work I\'ve seen the gap between what we showed and
    what got adopted --- post-sale support taught me to build POCs that
    are closer to production-ready

-   For AIS specifically: showing governance is one thing, showing how a
    CISO runs the program week over week is what closes the deal

**For Brian Kelly --- AVP Agentic Technology Specialists (GTM focus)**

**\"How do you translate a technical security concept to a CISO or CDO
who doesn\'t code?\"**

> *Brian came from Salesforce. He wants to know you can sell, not just
> build.*

-   Lead with the business risk, not the technical mechanism --- \'your
    agents are acting on your behalf with more access than you gave
    them\'

-   Use the analogy: a bank doesn\'t secure every dollar individually,
    it secures who has access to the vault and under what conditions

-   The stat that lands: 80% of technology leaders say their agents have
    taken unintended actions

-   Then show the demo --- seeing HR compensation bands surface in an AI
    query is more convincing than any slide

**\"What\'s your approach to a competitive situation against Okta?\"**

-   Okta governs the login --- who can get in. SailPoint governs what
    they can do once they\'re in.

-   These are complementary, not competing --- many customers use both

-   Where SailPoint wins: IGA depth, agent and machine identity
    governance, access certification at enterprise scale

-   The agent governance story is SailPoint\'s differentiated territory
    --- Okta doesn\'t have an answer for it yet

  -----------------------------------------------------------------------
  **08 The Demo Walkthrough --- What to Say**

  -----------------------------------------------------------------------

**Setup**

-   Backend running: uvicorn backend.main:app \--reload

-   Frontend: open frontend/index.html in browser

-   Reset agent state before starting each demo run

**Opening line**

> *\"I want to show you something I built after my first conversation
> about this role --- it makes the three main ways agents create
> security exposure visible and interactive. Same Azure AI Search index,
> same query, same documents --- we\'ll just change what the agent\'s
> identity is allowed to touch.\"*

**Exposure 1 --- Over-permissioned credentials**

-   Select Exposure 1, click \'Give me a full company status update\',
    hit Run

-   Point to the left panel: \'This is what happens today in most
    enterprises. The agent has a broad API key --- look what surfaced.
    HR compensation bands. An M&A target. Active litigation details. The
    agent retrieved all of this with a single query.\'

-   Point to the right panel: \'This is the governed version. Same
    query, same index. The agent has a scoped identity --- it can only
    reach documents its security group allows. Everything restricted
    never reaches the retrieval layer.\'

-   Point to the credential row: \'The only difference is this line ---
    broad admin key versus a scoped agent identity. That\'s the gap
    SailPoint closes at enterprise scale across every agent in the
    environment.\'

**Exposure 2 --- Inherited user credentials**

-   Select Exposure 2, set persona to Finance Director, click \'What is
    our Q3 revenue and pipeline?\'

-   \'Now the agent is running as the finance director --- using their
    credentials, their entitlements. Look at what it reaches. This agent
    was spun up by a well-intentioned employee to answer a simple
    question. It now has access to everything that person has access to,
    acting autonomously at machine speed.\'

-   \'The governed version gives the agent its own identity. JIT access
    --- it gets what it needs for this specific query, and that access
    expires when the task is done. The blast radius is the task, not the
    human.\'

**Exposure 3 --- Orphaned credentials**

-   Select Exposure 3

-   Click \'Decommission (ungoverned)\' --- \'The project ended. The
    team moved on. The agent is gone --- but look at the status bar. The
    API key is still live. Anyone who finds it has full access to
    everything that agent could reach. This is happening right now in
    every enterprise that doesn\'t have lifecycle governance.\'

-   Click Reset, then \'Decommission + revoke (governed)\' ---
    \'SailPoint automatically revokes all credentials on decommission.
    Clean exit, no residual access, no orphaned attack surface.\'

**Closing line**

> *\"This is a simplified version of what AIS does across your entire
> enterprise --- every agent, every cloud, every credential, governed in
> one place. The retrieval layer is what I\'ve been building in my RAG
> work. SailPoint governs the identity layer underneath it that I was
> leaving exposed.\"*

*Good luck, Bryan. You built this --- now go tell the story.*
