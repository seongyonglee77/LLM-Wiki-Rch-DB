---
record_id: ""
stem: ""
title: ""
authors:
  - "Last Name, First Name"
year: ""
type: "paper" # paper | book_chapter | conference_paper | review | conceptual | theoretical | book | report | other
research_design: "" # empirical | review | conceptual | theoretical | book | mixed | not_applicable
citation_key: ""
doi: ""
url: ""
metadata_status: "open" # open | locked
metadata_authority: "unverified" # unverified | publisher_pdf | publisher_page | crossref | openalex | legacy_zotero | human_verified
publication_stage: "" # online_first | version_of_record | in_press | book | chapter | conference | unknown
publication_dates: {} # Preserve Crossref online/print dates separately; never use deposit/index dates.
metadata_verification:
  status: "pending_publisher" # pending_publisher | needs_review | verified; independent of human open/locked approval
  checked_at: ""
  report: ""
citation_info:
  source_type: "journal"
  source_title: ""
  editors: []
  volume: ""
  issue: ""
  pages: ""
  article_number: ""
  publisher: ""

tags: []

summary:
  level: "deep" # quick | structured | deep
  status: "unsummarized" # unsummarized | summarized | needs_review
  structure_policy: "source_structure" # empirical_sections | source_structure | selective_sections
  source_coverage: "" # what was actually read, e.g. "full text pp. 1-9; figures not parsed"

provenance:
  pdf_path: "papers/"
  source_path: "sources/"
  parsed_with: "docling"
  source_hash: ""
  metadata_checked_at: ""
  metadata_sources: []

verification:
  summary_verified: false
  quote_verification_status: "partial" # verified | partial | failed | not_applicable
  quote_verification_pass_rate: 0.0
  claim_verification_pass_rate: 0.0
  requires_human_review: true
  verified_at: ""

related:
  wiki: []
  overviews: [] # at least one of overviews/concepts is populated after final mapping
  concepts: [] # at least one of overviews/concepts is populated after final mapping
  projects: [] # optional; only when semantically relevant
  questions: [] # optional; only when semantically relevant
  supersedes: []
  superseded_by: []
---

# Quick Card

## Bibliographic Metadata

- Source coverage:

## One-sentence Summary

## Keywords

# Structured Summary

## Purpose

## Background (Theory & Literature Review)

## Method

## Findings

## Discussion & Conclusion

# Deep Summary

> A card may be marked `summary.status: summarized` only through `scripts/fill_summary_cards.py` with per-paper evidence JSON. Every substantive claim must have an exact direct quotation. Add a positive page number only when the parsed source provides a reliable page marker; otherwise leave it blank, use `source_text`, and require manual page review. Do not invent quotations or page numbers or reopen the PDF solely for summary page verification.

### Quotation rule (mandatory)

**The Deep Summary is built on direct quotations.** Besides the claim sections, these five items each need at least one exact quotation checked against the parsed source: **Gaps & Research Questions, Theoretical Framework, Methodology (Method Evidence), Limitations, Conclusion**. Only when the source offers no quotable passage may an item say `No direct quotation:` with the reason. Paraphrase never replaces the quotation.

Evidence JSON: `detail_quotes.<item>` is a list of `{"quote", "page", "verification"}` or `{"no_quote_reason"}`; `source_coverage` is one line; `critical_notes` holds 1-5 short lines.

### Deep-summary extraction standard (mandatory)

Deep summary means a sufficiently detailed reconstruction of the paper's reasoning, evidence, and implications—not a short abstract or a list of generic takeaways. Extract as much source-grounded detail as the paper supports, especially for **Theory & Literature Review**, **Findings/Results**, and **Discussion/Implications**. For each of these major sections, provide:

1. a developed overview explaining the section's role in the paper;
2. at least three distinct substantive claims when the source provides them (more when needed to preserve important comparisons, themes, mechanisms, or quantitative results); if the source does not support three, add a `coverage_note` explaining the limit instead of padding the summary;
3. an interpretation of what each claim means;
4. an exact direct quotation as evidence for each claim, with a reliable page marker when available or `source_text` verification otherwise; and
5. a brief explanation of why the claim matters for the research question, contribution, limitation, or future work.

Fill every applicable heading and subheading in this template. If an item is absent or inapplicable, say so explicitly in that field and explain briefly in `Citation Notes`; do not leave blank headings or invent content to make the card look complete.

Use only the parsed source as evidence. Do not add background knowledge, causal language, certainty, novelty, importance, or implications beyond what the authors state or the reported evidence supports. Clearly distinguish the authors' claims from your interpretation; preserve the study design's limits (for example, association is not causation), sample/context boundaries, uncertainty, null or mixed results, disagreements, subgroup differences, analytical examples, and author caveats. A quotation must directly support the attached claim in context; quote enough exact wording to preserve its meaning, and do not use a quote as decoration for a stronger paraphrase. If evidence is missing, say that it is not reported or leave the claim out.

Complete each field for its actual purpose: state the paper's gap/questions; identify a framework only when the source does; describe context, participants, data, procedure, and analysis from the source (or explain why each does not apply/is not reported); summarize conclusions separately from results; list the paper's central claims without upgrading their strength; identify limitations and future work as reported by the authors, separating any clearly labelled reviewer observation; and make `Relevance to My Study` / `Possible Use in Literature Review` conditional and specific rather than asserting that the source supports a claim it did not test. Do not compress multiple findings into one vague sentence, replace results with unsupported paraphrase, or repeat the same evidence in a separate evidence table. Evidence belongs inline beneath the claim it supports.

## Summary Mode and Source Structure

- `empirical`: use Methodology and Findings when present.
- `review`: summarize scope, organization, synthesis, gaps, and implications; omit absent empirical sections.
- `conceptual` or `theoretical`: summarize concepts, framework, propositions, argument, contribution, and limitations.
- `book` or `book_chapter`: follow the actual book or chapter structure.
- `mixed` or `other`: follow the source headings and explain the chosen structure.

Do not create artificial Method, Participants, Data, or Findings sections for a non-empirical source. Omit non-applicable sections and record the reason in `Citation Notes`.

## Purpose

## Theory & Literature Review

### Section synthesis

Write a developed synthesis of the intellectual context: the main constructs, prior-study pattern, theoretical tension, and the gap that motivates this paper. Include at least three distinct evidence-backed claims when the source provides them.

- Claim: state a substantive literature-review claim.
  - Interpretation: explain how the claim relates to the paper's problem or gap.
  - Evidence: "Direct quotation" (p. N; source_page-verified), or (page unavailable; source-text-verified) when no page marker exists
  - Why it matters: explain its role in the paper's argument.

## Gaps & Research Questions

## Theoretical Framework

## Methodology

### Context

### Participants

### Data Sources

### Procedure

### Analysis Methods

## Findings

For empirical papers, report the major findings/results separately rather than compressing them into one paragraph. Preserve distinctions among themes, comparisons, quantitative results, examples, and analytic patterns. Include at least three distinct evidence-backed findings when the source provides them. For review or conceptual papers, use this heading only when the source has a results/argument section; otherwise omit it and explain the omission in `Citation Notes`.

- Finding/result: state the substantive result.
  - Interpretation: explain what the result shows.
  - Evidence: "Direct quotation" (p. N; source_page-verified), or (page unavailable; source-text-verified) when no page marker exists
  - Why it matters: connect the result to the research question or argument.

## Key Claims

## Discussion

Explain how the authors interpret the findings or argument, what contribution and implications they claim, what caveats shape the interpretation, and how the discussion returns to the stated gap. Include at least three distinct evidence-backed interpretive claims when the source provides them.

- Interpretation: state a substantive discussion claim.
  - Interpretation: explain the authors' reasoning and implication.
  - Evidence: "Direct quotation" (p. N; source_page-verified), or (page unavailable; source-text-verified) when no page marker exists
  - Why it matters: connect the discussion to contribution, limitations, or future work.

## Conclusion

## Unique Contributions

## Limitations

## Future Work

## Critical Notes

> The reader's assessment, not the authors' claims (1-5 short lines): what this paper **cannot** be cited for, and the main caveat about its design or evidence. Do not cite this section as the paper.

## Relevance to My Study

## Possible Use in Literature Review

## Citation Notes

## Related Synthesis Pages

> The summary builder populates this section with links to the applicable `wiki/overviews/`, `wiki/concepts/`, `wiki/projects/`, and `wiki/questions/` pages. A summarized record must not remain a synthesis orphan.

## Related Links
