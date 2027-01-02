---
name: database-design-review
description: Evaluate relational database designs, ER diagrams, SQL schemas, and ORM models against business requirements using Database Design for Mere Mortals. Use for schema reviews, normalization, keys, relationship integrity, and checking whether migrations, writes, and reports preserve the intended rules.
license: AGPL-3.0-only
---

# Database design review

Start with what users need to record and what they must be able to learn. A good design admits valid business events, prevents impossible states, and returns accurate answers as the business changes.

Use Michael J. Hernandez's *Database Design for Mere Mortals*, fourth edition, for the logical review. The [publisher's sample, chapter 2, pp. 22–23 and 27–29](https://ptgmedia.pearsoncmg.com/images/9780136788041/samplepages/9780136788041_Sample.pdf#page=52) explains the design objectives and how normalization fits into the process. The [chapter guide](https://www.informit.com/store/database-design-for-mere-mortals-9780136788058) maps the subjects below. The tests and SQL recommendations here are applications of those principles.

## Establish the scope

Identify the target and what the evidence describes. A diagram shows intent, migrations show a path between versions, and a catalog describes one deployed state. Reconcile discrepancies where possible. If there's no target, ask for the schema, diagram, or project path and a representative workflow. Avoid substituting an unrelated example.

Keep evaluation read-only. Use authorized metadata, code, tests, and anonymized examples. Run writes, migrations, and concurrent experiments only on disposable fixtures. Describe any checks you could only reason through.

## Review the logical model

Use the following questions for the requested scope. For a narrow change, follow the affected facts through their relationships and consumers.

| Focus | What to establish |
| --- | --- |
| Mission and current use · chs. 4–6 | Infer the purpose from requirements, forms, imports, and reports. Identify who records each fact, when it becomes true, and which decisions depend on it. Label assumptions. Ask only questions that could change the verdict. |
| Tables and fields · ch. 7 | Finish “one row represents …” for each subject, event, or association. Identify which key determines each fact. Try inserting, changing, and removing a fact independently. Show the specific duplication, lost history, or forced placeholder that would justify splitting a table or repeating group. |
| Keys · ch. 8 | Find minimal identifiers, including alternatives and combinations scoped by tenant or time. Check requiredness, uniqueness, and stability. A generated ID distinguishes rows even when two rows record the same business event. Verify that repetition really is forbidden. |
| Field specifications · ch. 9 | Define meaning, units, precision, permitted values, defaults, and absence. Distinguish unknown, inapplicable, and zero. Split a field when its parts need independent validation, retrieval, or change. |
| Relationships · ch. 10 | Describe minimum and maximum participation in **both** directions, including changes over time. Check how many-to-many links identify an occurrence, what happens on deletion, and whether optional links can dangle. A required child foreign key still lets the parent have zero children. |
| Business rules · ch. 11 | Express each material rule in domain language, with its source, scope, exceptions, and enforcement point. Distinguish valid stored states from legal transitions. Check all known writers, including imports, and identify rules that require coordination or human judgment. |
| Views and integrity · chs. 12–13 | Reconstruct a required answer and a plausible follow-up question. State what each result row means. Trace detail, aggregate, and validation results to their inputs. Test zero, one, and multiple matches, ties, and historical changes. |
| Growth and exceptions · ch. 15 | Try a credible change in requirements. For a snapshot, cache, or analytical projection, establish the time it describes, its authority, and how accuracy is maintained. Preserve a justified exception and record its cost. |

For example, an invoice line's agreed price and today's catalog price describe different facts. Change the catalog price and recompute yesterday's invoice. If the invoice changes despite a fixed-price agreement, the design lost a historical fact. Removing the line price as “redundant” would cause that failure.

## Check the implementation

Where implementation evidence exists, follow the relevant [33 checks adapted from Database Deslop](references/implementation.md). For a full review, cover the applicable groups across the schema, migration path, access rules, transactions, and reads. For a diagram alone, identify what the implementation would need to guarantee and leave runtime behavior unverified.

Confirm engine, version, driver, and relevant settings before prescribing syntax. Prefer a declarative constraint for a rule the engine can express. For a rule spanning rows or systems, identify what coordinates competing writes and what survives a failure. Check the actual guarantee even when the ORM declares the relationship.

## Deliver the evaluation

Lead with the most consequential finding or a bounded conclusion if none is confirmed. Rank findings by impact and likelihood. For each, give the rule and its source, the location in the model or code, a concrete counterexample and consequence, the smallest correction, and a verification that accepts a valid case and rejects or corrects the failing case. Account for existing data before tightening constraints.

Separate demonstrated failures, conditional risks, and unresolved business questions. A schema that permits a state provides no evidence that the state already exists. Identify protections that worked, significant gaps in coverage, and what evidence would resolve them. Cite the relevant design principle and, where behavior depends on the engine, its versioned documentation. Avoid compliance scores based on counting rules.
