# Third-party notices and release review

The project license covers the project's own distribution subject to separate notices. Preserve existing copyright notices, attribution, license texts and exceptions. The GNU GPL text is copyright the Free Software Foundation and is reproduced unchanged.

## Components to review

Inventory the exact release and each deployment image. The following are review categories, not a complete bill of materials or a grant to redistribute external software.

- Python packages, optional AI clients, orchestration libraries and transitive dependencies. Collect installed versions, license files and source locations from the actual build.
- Git, GitHub CLI, shells, containers and CI actions. Distinguish invoking an external executable from redistributing it.
- Hosted APIs, model terms and generated suggestions. Record applicable terms and provenance before reuse.
- Imported snippets, documentation, images and templates. Record the source, author, modifications and redistribution basis.

## Commercial clearance

For each component keep a private record of release hash, origin, rights holder, inbound terms, distribution channel, required notices, source-delivery method, reviewer and date. Publish required notices with each distribution. Hold unknown components out of commercial builds until cleared. Git authorship, a successful CI check and an automated license scan do not prove ownership.
