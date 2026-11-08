---
name: pre-build-discipline
description: Use when building — read wiki/transcripts before writing
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [evidence, source-discipline, pre-build, wiki-first]
    related_skills: [evidence-first-execution, hermes-agent]
---

# Pre-Build Discipline

When building, implementing, or creating anything for a project that has existing source material (wiki, docs, transcripts, prior analysis), READ THE SOURCE BEFORE WRITING CODE. Map names, feature descriptions, and external knowledge are NOT implementation specs.

## When to Use

- Implementing any feature for a project with existing wiki/docs/transcripts
- Building detectors, maps, analysis pipelines, or processing tools
- Any task where authoritative source material already exists
- User provides a list of names/labels and asks you to build something

## The Discipline

1. **Probe fact_store** → entity related to the feature
2. **Read the wiki/concept pages** → authoritative documentation with exact quotes
3. **Read the method doc** → definitive operational guide
4. **Read existing code** → see what's already there and what's wrong
5. **Read relevant transcripts** → primary teaching material if applicable
6. **Build grounded in the source** → every implementation references which section/quote it's based on

## The Pitfall

Building code from a list of names/descriptions without reading the authoritative documentation that already exists. The code is wrong not because the implementation is bad, but because the understanding was ungrounded. This wastes time and produces wrong code.

Known patterns from this user:
- Treated map names as implementation specs → built keyword-counting code instead of perceptual filters
- Built 9 map files without reading the 74KB wiki that contained the method's exact teaching
- The wiki existed 5.8 days BEFORE the code was written

Self-generated compressed output counts as UNVERIFIED too. A table, index, or model-list written in an earlier turn is not a source — label drift compounds through recompression (a process chain fused with one letter of it; an invented time-length stapled onto a tool's name). When building structure on top of any name-list — external OR your own prior output — re-open the authoritative page for each entry first. Same check as external names: name ≠ implementation spec.

## Verification Checklist

- [ ] Read wiki/concept pages before writing code
- [ ] Found the authoritative source that exists for this feature
- [ ] Compared understanding against what the source actually says
- [ ] Implementation references the source (section/quote)
- [ ] If building on a name-list (external or self-authored), every entry re-verified against its source page