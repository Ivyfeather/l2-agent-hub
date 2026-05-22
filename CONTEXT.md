# TL-Test-New Verification Context

This context defines the language used when discussing the TL-Test-New verification loop for HBL2 design work.

## Language

**TL-Test-New**:
The verification framework used to drive scenarios, collect results, and validate HBL2 behavior.
_Avoid_: test script, runner

**HBL2 Design**:
The hardware behavior being proposed, implemented, and validated through TL-Test-New.
_Avoid_: feature, patch

**Design Object**:
The combined verification subject consisting of TL-Test-New support and HBL2 hardware behavior.
_Avoid_: project, repo

**Matrix Scenario**:
A verification scenario that exercises matrix memory access behavior.
_Avoid_: matrix test, matrix case

**Trace Mode**:
A scenario-driving mode where a fixed operation sequence is used for reproduction and regression.
_Avoid_: replay mode, fixed test

**Matrix Access**:
A memory access whose semantics are identified as matrix-related.
_Avoid_: special access, matrix op

**Matrix Flag**:
The marker that distinguishes Matrix Accesses from ordinary memory accesses.
_Avoid_: tag, bit

**Matrix Request**:
A request carrying Matrix Access semantics.
_Avoid_: matrix transaction

**HBL2 TL Version**:
The HBL2 variant validated through the TileLink-facing path.
_Avoid_: tl2tl, TL-only build

**HBL2 CHI Version**:
The HBL2 variant validated through the CHI-facing path.
_Avoid_: tl2chi, OpenLLC build

**OpenLLC TestTop**:
The test top used to validate the HBL2 CHI Version.
_Avoid_: OpenLLC, OpenLLC code

**Verification Loop**:
The closed process of implementing HBL2 behavior, validating it with TL-Test-New, analyzing failures, and applying corrective HBL2 changes until the target scenario passes.
_Avoid_: workflow, CI loop

**Minimum Matrix Regression**:
The required Matrix Scenario validation that must pass in Trace Mode for both HBL2 variants before an HBL2 Design is accepted.
_Avoid_: smoke test, basic test

**Observable Completion**:
The externally visible condition that every issued request receives the expected completion response.
_Avoid_: timing match, waveform match

**TL-Test-New Pass**:
The acceptance result where TL-Test-New completes normally for the target scenario.
_Avoid_: no timeout, clean scoreboard

**Repair Ownership**:
The rule that a failed Minimum Matrix Regression is repaired in HBL2 Design unless evidence clearly assigns the failure to TL-Test-New support.
_Avoid_: bug ownership, blame

**Framework Evidence**:
Evidence that clearly assigns a failure to TL-Test-New support rather than HBL2 Design.
_Avoid_: framework-looking failure, harness suspicion

**Variant Semantic Symmetry**:
The rule that both HBL2 variants must preserve the same Matrix Access meaning even when their implementations differ.
_Avoid_: code symmetry, identical implementation

**TL-First Implementation**:
The rule that an HBL2 Design is implemented and validated on the HBL2 TL Version before the HBL2 CHI Version is implemented.
_Avoid_: simultaneous implementation, parallel implementation

**Anchor Variant**:
The first HBL2 variant used to prove Matrix Access semantics before carrying those semantics to the other variant.
_Avoid_: primary build, first target

**CHI Follow-Up**:
The implementation and validation stage that carries a TL-proven HBL2 Design into the HBL2 CHI Version.
_Avoid_: second pass, OpenLLC fix

**OpenLLC Boundary**:
The rule that OpenLLC TestTop may be adapted for validation, while OpenLLC implementation changes require human decision when protocol evidence is conclusive.
_Avoid_: OpenLLC fix, CHI-side fix

**CHI-Side Failure**:
A failure where the HBL2 TL Version passes but the HBL2 CHI Version does not.
_Avoid_: OpenLLC failure, CHI bug

**TL-Side Failure**:
A failure where the HBL2 CHI Version passes but the HBL2 TL Version does not.
_Avoid_: TL bug, tl2tl failure

**Shared Matrix Failure**:
A failure where both HBL2 variants fail the same Matrix Scenario.
_Avoid_: both failed, broad failure

**Waveform Escalation**:
The point where failure analysis must move from logs to waveform evidence.
_Avoid_: always dump waves, guess from logs

**Waveform Evidence Gate**:
The minimum waveform-backed explanation required before changing HBL2 after waveform escalation.
_Avoid_: waveform check, signal dump

**Repair Regression Scope**:
The validation scope required after a repair before the design can be accepted again.
_Avoid_: rerun scope, retest rule

**Design Request**:
The user-provided statement of a new HBL2 Design to implement and validate.
_Avoid_: task, feature request

**Support Modification Permission**:
The explicit allowance to modify TL-Test-New support for a Design Request.
_Avoid_: can edit framework, test changes allowed

**Trace Proposal**:
A candidate Trace Mode input generated from a Design Request before human acceptance.
_Avoid_: final trace, generated test

**Minimal Positive Trace**:
A short Trace Proposal that covers intended Matrix Access behavior without negative or stress behavior.
_Avoid_: stress trace, fuzz trace

**Acceptance Trace**:
A human-confirmed Trace Proposal that may be used as the target validation input.
_Avoid_: generated trace, draft trace

**Trace Identity**:
The naming convention that identifies which Matrix Access semantics an Acceptance Trace validates.
_Avoid_: test name, trace filename

**Acceptance Trace Stability**:
The rule that an Acceptance Trace is not changed to make a failing design pass.
_Avoid_: update the test, fix the trace

**Scenario Configuration**:
The TL-Test-New configuration that connects an Acceptance Trace to a Matrix Scenario.
_Avoid_: workaround config, test bypass

**Single-Owner Repair**:
The rule that one repair round changes either HBL2 Design or TL-Test-New support, not both, unless an integration mismatch requires paired changes.
_Avoid_: mixed fix, combined patch

**Failure Reclassification**:
The rule that the failure category must be reassessed after a partial repair changes which HBL2 variant passes.
_Avoid_: same root cause, keep fixing

**Write-Then-Read Coverage**:
The default coverage requirement that a Minimal Positive Trace observes a write through a later read.
_Avoid_: request-only coverage, completion-only coverage

**Ordinary Access Sanity Check**:
An optional non-matrix access used to check that Matrix Access support does not disturb ordinary memory behavior.
_Avoid_: required ordinary coverage, mixed trace

**Trace Format Validity**:
The requirement that a Trace Proposal obeys the supported Trace Mode operation format and agent-type mapping.
_Avoid_: trace-like input, pseudo trace

**Cross-Agent Address Fence**:
The requirement that different agent types must be separated by a fence when they access the same address.
_Avoid_: same-address interleave, implicit ordering

## Relationships

- A **Design Object** includes TL-Test-New support and **HBL2 Design** behavior.
- A **Matrix Scenario** may be driven by **Trace Mode**.
- A **Matrix Request** is a kind of **Matrix Access** identified by a **Matrix Flag**.
- The **Verification Loop** validates both the **HBL2 TL Version** and the **HBL2 CHI Version**.
- The **HBL2 CHI Version** uses **OpenLLC TestTop** for validation.
- The **Minimum Matrix Regression** accepts an **HBL2 Design** only when both HBL2 variants pass the **Matrix Scenario** in **Trace Mode**.
- The **HBL2 TL Version** and **HBL2 CHI Version** may differ internally, but they must agree on **Observable Completion** for the same **Trace Mode** input.
- A **TL-Test-New Pass** is the acceptance signal for each side of the **Minimum Matrix Regression**.
- **Repair Ownership** defaults to **HBL2 Design** and shifts to TL-Test-New only for trace, configuration, PortGen, or TestTop integration issues.
- **Framework Evidence** includes trace loading or mapping errors, invalid scenario configuration, PortGen interface mismatches, TestTop semantic wiring errors, and TL-Test-New crashes independent of DUT behavior.
- **Variant Semantic Symmetry** requires both HBL2 variants to preserve the same final **Matrix Access** semantics, even though implementation is staged.
- **TL-First Implementation** uses the **HBL2 TL Version** as the default **Anchor Variant** and delays **CHI Follow-Up** until the TL-side Matrix Scenario passes.
- **CHI Follow-Up** does not redefine **Matrix Access** semantics; it carries the TL-proven semantics into the **HBL2 CHI Version**.
- **OpenLLC Boundary** allows **OpenLLC TestTop** adaptation but escalates conclusive OpenLLC CHI protocol violations to a human decision.
- A **CHI-Side Failure** must distinguish HBL2 CHI behavior, **OpenLLC TestTop** adaptation, and OpenLLC protocol behavior; the default hypothesis is HBL2 CHI behavior.
- A **TL-Side Failure** defaults to HBL2 TL behavior and still requires both variants to be revalidated after repair.
- A **Shared Matrix Failure** is diagnosed first against shared Matrix Access meaning before protocol-specific behavior.
- **Waveform Escalation** is required when run logs cannot assign a failure boundary or when a repaired run fails again.
- **Waveform Evidence Gate** requires showing that TL-Test-New issued the expected Matrix Request, HBL2 received and preserved Matrix Access semantics, and HBL2 produced a missing, wrong, or incomplete response.
- **Repair Regression Scope** follows the active stage after an HBL2 Design repair and requires a complete **Minimum Matrix Regression** before final acceptance.
- A **Design Request** must identify the intended **Matrix Access** semantics and the target trace, while acceptance defaults to the specified trace producing a **TL-Test-New Pass**.
- **Support Modification Permission** defaults to no TL-Test-New support modification unless explicitly granted for trace, configuration, PortGen, or TestTop support.
- A **Trace Proposal** may be generated from **Matrix Access** semantics, but it becomes an acceptance trace only after human confirmation.
- An **Acceptance Trace** may be written into the repository and connected to configuration only after human confirmation.
- A **Trace Proposal** for the Verification Loop defaults to a **Minimal Positive Trace**.
- A **Minimal Positive Trace** defaults to **Write-Then-Read Coverage** unless a Design Request explicitly narrows the behavior under test.
- An **Ordinary Access Sanity Check** may be suggested in a **Trace Proposal** but is not required by the **Minimum Matrix Regression**.
- **Trace Format Validity** requires each operation to be issued by an allowed agent type, with fence operations defaulting to agent 0.
- **Cross-Agent Address Fence** requires a fence between same-address accesses from different agent types, while different addresses may be accessed without such separation.
- **Trace Identity** should include the DUT or HBL2 scope, the Matrix Scenario, and the Matrix Access semantics.
- **Acceptance Trace Stability** allows trace changes only when the confirmed trace is invalid or fails to express the confirmed design semantics.
- A **Scenario Configuration** may connect an **Acceptance Trace** to TL-Test-New but must not weaken validation to make a failing design pass.
- **Single-Owner Repair** keeps each repair round owned by either **HBL2 Design** or TL-Test-New support unless integration evidence requires paired changes.
- **Failure Reclassification** is required when a repair turns a shared failure into a **CHI-Side Failure** or **TL-Side Failure**.

## Example dialogue

> **Dev:** "Should this **Matrix Scenario** pass on only the **HBL2 TL Version**?"
> **Domain expert:** "No. Start with **TL-First Implementation**, but the **Verification Loop** is complete only when the same **HBL2 Design** is validated on both the **HBL2 TL Version** and the **HBL2 CHI Version**."

## Flagged ambiguities

- "OpenLLC" can mean the broader OpenLLC codebase or only the **OpenLLC TestTop** used for CHI validation; resolved: this context uses **OpenLLC TestTop** when no OpenLLC source modification is intended.
- "tl2tl" and "tl2chi" are implementation-facing names; resolved: use **HBL2 TL Version** and **HBL2 CHI Version** in design discussion.
- "test passed" can mean individual checks such as timeout, data correctness, or scoreboard convergence; resolved: use **TL-Test-New Pass** for the framework's normal completion result.
