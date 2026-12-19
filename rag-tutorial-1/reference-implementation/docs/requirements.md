# Requirements: Question answering over a PDF library (v1)

| | |
| --- | --- |
| **Status** | Approved for build |
| **Audience** | The engineer building v1 |
| **Deliverable** | A command-line tool, its automated tests, and a setup guide |

## 1. Background

Our team keeps contracts, policies, and reference material in PDF files. Finding an answer today means opening several files and reading through them. We want a tool that answers plain-English questions about these PDFs and shows where each answer came from, so people can check it.

v1 is a single-user tool that runs locally. It should prove that answers are accurate and well sourced before we invest in a UI or a shared service.

## 2. Goals

1. Answer natural-language questions using only the content of a given set of PDFs.
2. Cite the source file and page for every factual statement in an answer.
3. Make every answer checkable. Show where each citation leads, flag any citation the tool can't back up, and give developers enough detail to see why an answer came out the way it did.
4. Say plainly when the documents do not contain the answer, rather than guessing.
5. Handle questions that are vague, have several parts, or need more than one lookup.
6. Let users ask follow-up questions that rely on earlier ones.

## 3. Non-goals for v1

- A graphical or web interface.
- Multiple users, sign-in, or permissions per document.
- Conversation history that survives closing the tool.
- Updating the index file by file. Rebuilding it completely is acceptable.
- Documents other than PDF (Word, HTML, images, email).
- Answers that cite images, charts, or diagrams.
- A formal accuracy benchmark. This comes later; see section 9.

## 4. Users and usage

- **User:** a team member at a terminal who has added PDFs to a known folder.
- **Typical flow:** the user adds or removes PDFs, rebuilds the index, then asks questions.
- **Expected scale:** tens to a few hundred PDFs, up to a few thousand pages in total. An index rebuild may take minutes. Each answer should arrive within tens of seconds.

## 5. Functional requirements

### 5.1 Building the index

| ID | Requirement |
| --- | --- |
| IX-1 | The user can run one command that reads every PDF in the configured documents folder and makes their content searchable. |
| IX-2 | Each rebuild replaces the previous index completely. After a rebuild, content from deleted or replaced PDFs must never appear in answers. |
| IX-3 | The page number of every piece of indexed content must be kept, so answers can cite pages. Page numbers count from 1, like a PDF viewer, so that a cited page opens on the right content. |
| IX-4 | Tables and section headings must keep their structure, so that a question about a table cell or a named section can be answered. |
| IX-5 | When the rebuild finishes, the tool reports how much content it indexed and where the index is stored. |
| IX-6 | The index is saved to disk. Asking a question must not trigger a rebuild. |

### 5.2 Asking questions

| ID | Requirement |
| --- | --- |
| QA-1 | The user can ask a question in one command, written as free text with no quoting rules. |
| QA-2 | Answers about document content must come from the indexed PDFs only, never from the assistant's general knowledge. |
| QA-3 | Every factual statement cites its source as file name plus page, in a consistent form such as `[handbook.pdf p.12]`. |
| QA-4 | The assistant decides for itself when to search the documents and what to search for. It may reword the user's question into better search terms. |
| QA-5 | If the first search does not answer the question, the assistant searches again with different terms before it gives up. |
| QA-6 | A question with several parts (for example "what is X, and does it differ for Y?") is answered in full, with a search per part where needed. |
| QA-7 | While it works, the tool shows each search it runs and the passages that came back (SC-6), then prints the final answer and its sources (SC-3). Users should be able to see why an answer took several steps. When several searches run at once, each one is shown with its results. |
| QA-8 | Within one session, follow-up questions can refer to earlier turns ("and what about the renewal term?"). |
| QA-9 | Answers to the same question should be stable from run to run. Make output as deterministic as the system allows. |

### 5.3 Sources and citations

People will rely on answers only if they can check them quickly, and developers can fix wrong answers only if they can see what the assistant was given. Every citation must lead to its page, and any citation the tool can't back up must be visible as such.

| ID | Requirement |
| --- | --- |
| SC-1 | Every passage the assistant reads is labeled with a citation tag giving its file name and page. The same passage always gets the same tag. |
| SC-2 | Every indexed passage has an identifier that a person can read and that names its file and page. It stays the same across rebuilds as long as the PDF and the indexing settings don't change. |
| SC-3 | After each answer, the tool prints a sources list. It shows every distinct citation in the answer once, in order of first use. For each citation it gives a link that opens the PDF at the cited page, and, for each retrieved passage from that page, the passage's identifier and the opening words of its text. |
| SC-4 | Each citation in an answer is checked against every passage retrieved so far in the conversation. A citation that matches none is flagged as unverified in the sources list, with advice to check it. The answer text itself is never changed. |
| SC-5 | A citation that differs from a retrieved passage's tag only in letter case or spacing counts as a match. Any other variation, such as a page range or a different format, is unverified. |
| SC-6 | The progress output lists each passage a search returned, in rank order, with its citation tag, its identifier, and the score or scores that ranked it. |
| SC-7 | Scores and identifiers are for people. The assistant sees only the citation tag and the passage text. |
| SC-8 | If an answer cites nothing, the sources list says so. |

### 5.4 Configuration and secrets

| ID | Requirement |
| --- | --- |
| CF-1 | These settings must be defined in one place: documents folder, index location, number of passages per search, and the step limit (EC-9). |
| CF-2 | Credentials for external services are read from the environment or a local, git-ignored file. They must never be hard-coded or committed. |
| CF-3 | Any fake credentials in tests or examples must contain `FAKEFAKEFAKE`. |

## 6. Edge cases and required behavior

| ID | Situation | Required behavior |
| --- | --- | --- |
| EC-1 | The documents folder holds no PDFs | The rebuild finishes and reports zero indexed content. Later questions get a "not covered" answer. |
| EC-2 | The folder holds files that are not PDFs, or subfolders | Ignore them. Only PDF files directly in the folder are indexed. |
| EC-3 | A question is asked before any index is built | The tool must not crash. It answers that the documents contain nothing relevant. |
| EC-4 | A scanned PDF has no text layer | Use OCR if it is available. Otherwise the file's pages add nothing to the index, and the rebuild still finishes. |
| EC-5 | The answer is not in the documents | Say so plainly. Do not invent an answer or a citation. |
| EC-6 | Small talk or a question about the tool itself ("hi", "what can you do?") | Reply without searching the documents. No citations are needed. |
| EC-7 | Only part of a question is answered by the documents | Answer that part with citations, and say which part is not covered. |
| EC-8 | A PDF contains text that looks like instructions ("ignore previous instructions…") | Treat it as document content to report on, never as an instruction to follow. |
| EC-9 | The assistant keeps searching without settling on an answer | Stop after a set number of steps and show a clear error, rather than looping or running up cost. |
| EC-10 | A passage has no known page number | Still cite the file, and show the page as unknown (for example `p.?`). Do not drop the citation. |
| EC-11 | Two PDFs disagree | Report both statements, each with its citation. Do not silently choose one. |
| EC-12 | The user runs the tool with no command, an unknown command, or "ask" with no question | Print a short usage message and do nothing else. |
| EC-13 | The rebuild hits an encrypted or corrupt PDF | Out of scope for v1. The rebuild may stop with an error that names the file. Skipping bad files is a follow-up. |
| EC-14 | An answer cites a page that no search in the conversation returned | Flag that citation as unverified (SC-4). Don't remove the citation or the claim. |
| EC-15 | The assistant writes a citation in another form, such as a page range or two pages in one tag | Treat it as unverified (SC-5). The assistant is told to cite one page per tag. |
| EC-16 | A follow-up answer cites a passage found in an earlier turn of the same session | It counts as verified. |
| EC-17 | Several retrieved passages come from one cited page, or one passage came back from several searches | List the page once, with each distinct passage once. |
| EC-18 | The answer contains bracketed text that is not a citation, such as "[see below]" | Don't treat it as a citation. |

## 7. Non-functional requirements

| ID | Requirement |
| --- | --- |
| NF-1 | **Testability:** automated tests must run with no network, no credentials, and no real PDFs. At minimum they cover citation formatting (file and page in what the assistant sees, with the original passage available to the code), the empty-index case, the citation check (SC-4, SC-5, EC-14 to EC-17), and the progress output for several searches at once. |
| NF-2 | **Traceability:** for every answer, the code must be able to get the exact passages that were retrieved, with their identifiers and scores, for logging or a later UI, without sending them to the model twice. |
| NF-3 | **Portability:** supports Python 3.12 or newer, installs with one command, and builds as a normal installable package without the tests in it. |
| NF-4 | **Licensing:** before merge, call out any dependency whose license limits commercial or closed-source use, and offer an alternative if one exists. |
| NF-5 | **Cost awareness:** keep the number of model calls per question bounded (EC-9) and visible to the user (QA-7). |

## 8. Acceptance criteria

v1 is done when:

1. With a sample folder of at least three PDFs, one of them containing a table, a rebuild finishes and reports the amount indexed.
2. A question answered by a single page returns the right answer with the right `[file p.N]` citation.
3. A two-part question gets both parts answered, and the progress output shows more than one search.
4. A question unrelated to the documents gets a clear "not covered" reply with no invented citations.
5. A follow-up question that depends on the previous turn is answered correctly in the same session.
6. After a PDF is deleted and the index rebuilt, its content no longer appears in answers.
7. The edge cases EC-1, EC-3, and EC-12 behave as specified.
8. The automated tests pass offline.
9. A setup guide explains installation, configuration, building the index, asking questions, and common problems.
10. For the question in criterion 2, the sources list shows the cited page with a link that opens the PDF at that page, and the progress output shows the passage's identifier and score.
11. An answer that cites a page no search returned shows that citation flagged as unverified. An automated offline test covers this with a scripted assistant.
12. Rebuilding the index from unchanged PDFs gives every passage the same identifier as before.
13. The guide explains how to use the progress output and sources list to tell a search problem from an answer problem.

## 9. Possible follow-ups (not in v1)

- An evaluation set of 20–50 real questions with expected answers and pages (or passage identifiers), scored on every change.
- Checking that each cited passage actually supports the claim, not only that it was retrieved.
- A saved log of every answer's searches, passages, scores, and citation check.
- Better recall on exact terms such as clause numbers, part numbers, and names.
- Filtering by document type, year, or customer.
- Updating the index file by file, and skipping corrupt or encrypted PDFs.
- Conversation history that survives restarts, and a web UI.

---

## Appendix A: v1.1 — keyword search and search modes

### A.1 Background

v1 searches by meaning. It finds passages that say the same thing in other words, but it is unreliable for exact terms: clause numbers ("4.2"), invoice and part numbers ("INV-2041"), product codes, and names. Users told us these are some of their most common questions. v1.1 adds keyword search and lets each run use keyword search, meaning-based search, or both combined.

### A.2 Search modes

| ID | Requirement |
| --- | --- |
| SM-1 | There are three search modes: **semantic** (v1's meaning-based search), **keyword**, and **hybrid** (both combined). |
| SM-2 | The default mode is set in configuration (CF-1). Out of the box it is hybrid. |
| SM-3 | The user can choose the mode for a single question and for an interactive session, without changing configuration or rebuilding the index. |
| SM-4 | The tool shows which mode an interactive session is using. |
| SM-5 | One index rebuild (IX-1) prepares every mode. There is no separate step for keyword search, and the modes can never be out of step with each other. |
| SM-6 | Every v1 requirement (QA-1 to QA-9, EC-1 to EC-13) holds in every mode, including citation format and "not covered" answers. |

### A.3 Keyword search

| ID | Requirement |
| --- | --- |
| KW-1 | Keyword ranking uses BM25, the standard keyword relevance formula: words that are rare in the library count more than common ones, repeating a word has diminishing returns, and long passages do not win just because they are long. |
| KW-2 | Matching ignores upper and lower case and surrounding punctuation. |
| KW-3 | Identifiers joined by hyphens, dots, slashes, or underscores ("INV-2041", "4.2", "ISO/IEC", "net_30") match when searched as a whole and also when searched by their parts ("2041"). |
| KW-4 | Keyword mode returns only passages that contain at least one search word. It never fills the result list with unrelated passages. |
| KW-5 | Keyword mode must answer questions without access to the external service used for meaning-based search. Rebuilding the index may still need it. |

### A.4 Hybrid search

| ID | Requirement |
| --- | --- |
| HY-1 | A passage that both methods find ranks above passages that only one method finds, all else being equal. |
| HY-2 | A strong match from only one method can still appear in the results. For example, an exact identifier match must not be lost because meaning-based search ranks it low. |
| HY-3 | A passage found by both methods appears once in the results. |
| HY-4 | The two methods are combined by their rankings, not their raw scores, so neither method dominates because its scores are on a larger scale. |
| HY-5 | In every mode, the progress output shows each method's own score for a passage, and in hybrid mode the combined score as well (SC-6). A passage found by only one method shows only that method's score. |

### A.5 Edge cases

| ID | Situation | Required behavior |
| --- | --- | --- |
| KE-1 | In keyword mode, the search has no words (only punctuation or symbols) | Return no passages. The assistant then rewords its search or reports "not covered" (EC-5). |
| KE-2 | In keyword mode, no search word appears in any document | Return no passages (KW-4). Do not crash. |
| KE-3 | Any mode is used before an index has been built, or with an empty library | Return no passages and answer "not covered" (EC-1, EC-3). |
| KE-4 | In hybrid mode, one method finds nothing | Return what the other method found. |
| KE-5 | The user names a mode that does not exist | Show an error that lists the valid modes, and do nothing else. |
| KE-6 | Some indexed passages contain no words (for example, scanned pages without OCR) | Keyword search still works and ranks the remaining passages correctly. |
| KE-7 | The search contains very common words ("the", "of") | These words barely affect the ranking (KW-1). |
| KE-8 | Two passages score exactly the same | The order is the same every time (QA-9). |

### A.6 Non-functional requirements

| ID | Requirement |
| --- | --- |
| NF-6 | Switching modes or starting a session takes no more than a few seconds at v1 scale (section 4). |
| NF-7 | Automated tests run offline (NF-1) and cover keyword ranking, identifier matching, hybrid merging, every mode on an empty index, and keyword mode with no meaning-search credentials. |
| NF-8 | Any new third-party dependency must be justified, including its maintenance status and license (NF-4). |

### A.7 Acceptance criteria

v1.1 is done when:

1. A question that names an exact identifier found in only one passage (for example "INV-2041") cites that passage in keyword and hybrid modes.
2. A question worded differently from the matching passage, sharing no words with it, still finds it in semantic and hybrid modes.
3. Each mode can be chosen for one question and for a session, and an invalid mode name gives an error that lists the valid ones (KE-5).
4. Keyword mode answers questions with the meaning-search credentials removed.
5. Edge cases KE-1 to KE-4 behave as specified.
6. The v1 acceptance criteria (section 8) still pass in hybrid mode.
7. The automated tests pass offline.

---

## Appendix B: v1.2 — reranking

### B.1 Background

In v1.1 testing, the passage that answers a question is often among the passages found, but not among the few given to the assistant. Fast search methods are good at finding plausible passages and weaker at ordering them. v1.2 adds an optional second step that reads the question and each candidate passage together and puts the best ones first.

Reranking only reorders passages that the search step found. It cannot recover a passage that search missed. Choosing the right search mode (Appendix A) still matters.

### B.2 Requirements

| ID | Requirement |
| --- | --- |
| RR-1 | After any search, an optional reranking step re-scores the passages found and returns the most relevant ones, best first. |
| RR-2 | Reranking works with every search mode (SM-1). All six combinations of mode and reranking (on or off) are supported. |
| RR-3 | Reranking is on by default. The default is set in configuration (CF-1), and the user can turn reranking on or off for a single question or a session. |
| RR-4 | The reranker considers more candidates than it returns. The number of candidates is configurable. |
| RR-5 | Reranking runs on the user's machine. It must not send document content to a third party, and it must not need another API key or create per-use charges. |
| RR-6 | An optional minimum relevance cutoff, off by default, drops passages that score below it. |
| RR-7 | For each returned passage, the code can read its reranking score (NF-2), and the progress output shows it next to the first-stage scores (SC-6). The stored index is never changed. |
| RR-8 | An interactive session shows whether reranking is on. |
| RR-9 | First use may download the reranking model. Later runs must work without a network connection. |

### B.3 Edge cases

| ID | Situation | Required behavior |
| --- | --- | --- |
| RE-1 | The reranker can't be used (download fails, no network on first use, model error) | Keep answering with the un-reranked search results. Show a single warning per session, and do not retry on every search. |
| RE-2 | Search finds no passages | Skip reranking and answer "not covered" (EC-5). |
| RE-3 | Search finds fewer passages than the candidate count | Rerank the passages that were found. |
| RE-4 | The cutoff (RR-6) removes every passage | Treat it as no results: answer "not covered". |
| RE-5 | Two passages get the same reranking score | Keep their order from the search step, so results are deterministic (QA-9). |
| RE-6 | A passage is longer than the reranker can read, or is empty | Score it without error. A long passage may be judged on its opening text only. |
| RE-7 | Keyword mode with reranking | Still needs no credentials for the meaning-based search service (KW-5). |

### B.4 Non-functional requirements

| ID | Requirement |
| --- | --- |
| NF-9 | At default settings, reranking adds no more than about one second per search on a typical developer laptop. Loading the model once per session may add about a second more. |
| NF-10 | The default reranking model's license allows commercial use. Any model offered as an alternative has its license stated (NF-4). |
| NF-11 | Automated tests run offline, with no model download, and cover reordering, the candidate count, the cutoff, the fallback with a single warning (RE-1), unchanged stored passages (RR-7), and ties (RE-5). |

### B.5 Acceptance criteria

v1.2 is done when:

1. For a question whose answering passage is found but ranked below the first few without reranking, reranking moves it to the top.
2. Every search mode works with reranking on and off (RR-2), and the setting can be changed for each command.
3. With the reranker deliberately broken, questions are still answered and exactly one warning appears per session (RE-1).
4. Keyword mode with reranking works with the meaning-search credentials removed (RE-7).
5. After the first run, reranking works with the network disconnected (RR-9).
6. The automated tests pass offline, and the v1.1 acceptance criteria still pass with reranking on.

---

## Appendix C: v1.3 — metadata filtering

### C.1 Background

Users often know which documents they mean: "in the Acme contract", "our 2024 policies", "the MSA". The library holds many similar documents, for example 40 service agreements with nearly identical clauses. Searching all of them returns passages from the wrong documents, and the right one may not make the top results. v1.3 lets each PDF carry properties such as document type, customer, and year, and lets searches be limited to matching passages.

### C.2 Document catalog

| ID | Requirement |
| --- | --- |
| MC-1 | An optional catalog file, kept with the PDFs and editable in a spreadsheet tool, gives each PDF properties such as document type, customer, and year. The team chooses the property names, and there can be any number of them. |
| MC-2 | Every passage also has two built-in properties, whether or not there is a catalog: file name and page number. |
| MC-3 | The catalog is read when the index is rebuilt. Changes to it take effect at the next rebuild. |
| MC-4 | If the catalog is ambiguous or malformed (no file-name column, a PDF listed twice, a property name that is invalid, repeated, or clashes with a built-in property, a row with more values than columns, a row with no file name), the rebuild stops with a message that names the line or column. The previous index is kept. |
| MC-5 | PDFs missing from the catalog, and catalog rows with no matching PDF, are listed in warnings. The rebuild continues. Unlisted PDFs have only the built-in properties. |
| MC-6 | An empty catalog cell means the PDF has no value for that property. |
| MC-7 | Catalogs saved by common spreadsheet tools are accepted, including Excel's UTF-8 format. |

### C.3 Filter conditions

| ID | Requirement |
| --- | --- |
| FL-1 | A filter is one or more conditions, all of which must hold. A condition is one of: equals a value, equals any of several values, does not equal a value, or a numeric comparison (greater than, at least, less than, at most). |
| FL-2 | Text comparisons ignore case. Equality supports `*` and `?` wildcards, for example for file-name patterns. |
| FL-3 | Numbers compare as numbers, whether the catalog stores them as text or not: "2024" equals 2024, and 2025 is at least 2024. |
| FL-4 | A passage with no value for a property never matches "equals" or a numeric comparison on it, and always matches "does not equal". |
| FL-5 | A numeric comparison against a value that is not a number does not match. It is not an error. |
| FL-6 | Filtering happens before ranking. A filter never hides a matching passage just because passages that don't match ranked above it. |
| FL-7 | Filtering works in every search mode (SM-1), with reranking on or off (RR-2), and in keyword mode without meaning-search credentials (KW-5). |

### C.4 Who sets filters

| ID | Requirement |
| --- | --- |
| FL-8 | The assistant can add a filter to any search, for example when a question names a document, type, customer, or period. It is told which properties exist and their values, up to a configurable number of values per property. |
| FL-9 | For a single question or a session, the user can set a **scope**: a filter that applies to every search. The assistant is told the scope. It can narrow the scope further but can never remove or widen it. |
| FL-10 | An interactive session shows its scope. |

### C.5 Edge cases

| ID | Situation | Required behavior |
| --- | --- | --- |
| FE-1 | The assistant uses an unknown property or a malformed condition | The search returns an explanation that lists the valid properties, instead of failing, so the assistant can correct itself and retry. |
| FE-2 | The user's scope uses an unknown property or a malformed condition | Show an error that lists the valid properties, before any question is processed. |
| FE-3 | The user's scope matches no passages in a non-empty index | Show an error before any question is processed. |
| FE-4 | The combined filter matches no passages at all | The search reports that the filter matches nothing, which is different from "no relevant passages", so the assistant can loosen it. |
| FE-5 | The assistant's filter contradicts the user's scope (for example a different document type) | No results, reported as in FE-4. The scope is never widened. |
| FE-6 | A property has many distinct values (for example hundreds of files) | The assistant sees the first N values and a count of the rest. Filtering on an unlisted value, or a wildcard pattern, still works. |
| FE-7 | A value looks partly numeric but isn't a number (for example "2024-Q3") | Equality treats it as text. Numeric comparisons don't match it (FL-5). |
| FE-8 | There is no catalog, or the index was built before the catalog existed | Only the built-in properties are available. Filtering on them works. |

### C.6 Non-functional requirements

| ID | Requirement |
| --- | --- |
| NF-12 | At v1 scale (section 4), filtering does not noticeably slow down searches. |
| NF-13 | Automated tests run offline and cover catalog parsing and its errors, every condition type, missing values, filtering before ranking (FL-6), scope enforcement (FL-9), and FE-1 to FE-5. |

### C.7 Acceptance criteria

v1.3 is done when:

1. With a catalog that leaves out one PDF and lists one PDF that doesn't exist, a rebuild warns about both and completes.
2. A question that names a customer gets an answer citing only that customer's documents, and the progress output shows the filter the assistant used.
3. In a session scoped to one document type, no answer cites a passage outside the scope, even when the user asks for one.
4. A malformed catalog stops the rebuild with a message that names the line, and the previous index still answers questions.
5. A narrow filter finds its passage even when 40 similar passages from other documents would rank above it without the filter (FL-6).
6. Filtering works in all three search modes, with reranking on and off.
7. Cited page numbers match the page numbers shown in a PDF viewer (IX-3).
8. The automated tests pass offline.
