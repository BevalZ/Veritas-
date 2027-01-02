# GitHub comparison, 2027-01-02

Read upstream project descriptions and READMEs, including the three projects
credited in this repository. This is a sample of public repositories.
The comparison covers documented behavior, not measured accuracy.

- [refaudit](https://github.com/uw-share-lab/refaudit) separates unreachable
  sources from identifier mismatches. It avoids caching unresolved checks.
  Use this distinction in reference and resource retries.
- [RefChecker](https://github.com/markrussinovich/refchecker) verifies metadata
  against sources. An HTTP response alone cannot establish a title match.
- [OpenReviewer](https://github.com/AliManjotho/open-reviewer) splits review by
  aspect and consolidates findings. Preserve our existing evidence chain.
- [olmOCR](https://github.com/allenai/olmocr) exposes page retry limits and
  workspace progress. Retain successes and retry on the next run.
- [Docling](https://github.com/docling-project/docling) separates document
  conversion from consumers. Keep extraction state tied to actual inputs.
- [Redis Streams](https://github.com/redis/docs/blob/main/content/commands/xrange.md)
  illustrates resuming after the last delivered ID. Separate the log cursor
  from the window size in memory. No server or dependency is needed.
- Existing references [geng](https://github.com/wooly99/geng-academic-fraud-detector),
  [AcademicIntegrityHunter](https://github.com/NeoSpecies/AcademicIntegrityHunter)
  and [academic-integrity-geng](https://github.com/jingshouyan/academic-integrity-geng)
  inform the human review workflow. Do not import their scoring rules.
