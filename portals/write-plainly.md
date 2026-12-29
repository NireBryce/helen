#: about: how to write docs, comments, commit messages and issues so that a reader understands them
<!-- block:write-plainly.intro -->
## Writing plainly

This applies to everything written in this repository: agent instructions, docs, code
comments, commit messages, pull requests and issues. Many readers arrive from a search or a
link, and have not read the page from the top. Rewrite a sentence if such a reader would have
to guess what it refers to, what a term means, or why a rule exists.
<!-- /block:write-plainly.intro -->

<!-- block:write-plainly.lead -->
- Lead with the instruction or fact, then give the reason in one sentence. A reader who
  knows the reason can handle a case that the rule does not mention.
<!-- /block:write-plainly.lead -->
<!-- block:write-plainly.headings -->
- A heading is for navigation and the text under it is for clarity. Readers
  skim without re-reading the heading, so the text has to make sense without
  its words: the heading is not the first half of a sentence. A bullet is fine.
  Under "Before you start", write "do all work in a worktree", not "a
  worktree". Under "Applies to", state the case itself ("a sweep of the docs that is
  the whole task"), not "use this when asked to sweep". Begin a section with a
  sentence that names its subject, also when a table, a block of code or a
  numbered list follows.
<!-- /block:write-plainly.headings -->
<!-- block:write-plainly.sentences -->
- Write complete sentences. Do not leave out the subject or the verb because a
  heading, a bold label, the header of a column, the line before a list or the
  previous sentence implies it. Repeating words from the heading is fine. Table
  cells, lists of commands or paths, and the `description` of a skill can be
  shorter.
<!-- /block:write-plainly.sentences -->
<!-- block:write-plainly.terms -->
- Use imperatives for instructions and plain declaratives for facts. Define a
  term at first use and call the same thing by the same name throughout.
<!-- /block:write-plainly.terms -->
<!-- block:write-plainly.commands -->
- Show a command with its expected output instead of describing it with
  adjectives.
<!-- /block:write-plainly.commands -->
<!-- block:write-plainly.filler -->
- Cut emphasis and filler (*deliberately, critically, importantly, notably,
  actually, genuinely, simply*, "it's worth noting", "the key insight", "turns
  out"). If a point matters, say what breaks when it is ignored.
<!-- /block:write-plainly.filler -->
<!-- block:write-plainly.literal -->
- Say literally what you mean: no metaphors ("bitten", "footgun", "paper
  over"), no rhetorical questions, no "not X, but Y" framing where a direct
  statement works, and no triplets chosen for rhythm.
<!-- /block:write-plainly.literal -->
<!-- block:write-plainly.instruction -->
- Write the instruction itself, not a saying or a description of the mistake that it
  prevents.
<!-- /block:write-plainly.instruction -->
<!-- block:write-plainly.actor -->
- Name who acts: "`check` reads the lock file", not "the lock file is read". Do not give a
  file or a script wishes or knowledge. Repeat the noun when "it" would refer to something
  more than a clause back.
<!-- /block:write-plainly.actor -->
<!-- block:write-plainly.process -->
- Do not narrate your own process ("I found", "we discovered"). State the
  result. For an incident, write one dated line of facts.
<!-- /block:write-plainly.process -->
<!-- block:write-plainly.variables -->
- Name variables for what they hold. No one-character names in any language;
  `_` for an ignored value is the only exception.
<!-- /block:write-plainly.variables -->
<!-- block:write-plainly.dates -->
- Write absolute dates ("as of 2026-12-14"), never "now" or "recently". Do not
  copy a count, a version or a value from another file: point at the file.
<!-- /block:write-plainly.dates -->
<!-- block:write-plainly.likely -->
- Write "likely" for a cause until you have read it in the code or reproduced it, and say
  what would confirm it.
<!-- /block:write-plainly.likely -->
<!-- block:write-plainly.severity -->
- Keep severity in proportion. Say "this is broken, and here is the fix", and do not write
  it up as an incident.
<!-- /block:write-plainly.severity -->
