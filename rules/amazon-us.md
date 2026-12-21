# Amazon US listing rules (summary)

verified: 2026-12-21

> The skill reads the `verified` date above on every run and asks for a re-check when it is more than 90 days old.
> After re-checking, update this date. When a rule changes, also update `scripts/rules_data.py` and section 2 of the design document.

## Sources (official Seller Central US pages)

- Product title requirements: https://sellercentral.amazon.com/help/hub/reference/external/GYTR6SYGFA5E3EQC
- Bullet point requirements: https://sellercentral.amazon.com/help/hub/reference/external/GX5L8BF8GLMML6CX
- Search optimization: https://sellercentral.amazon.com/help/hub/reference/external/GNYWHX2TP7C8GXHK

## Title

- **Requirements**: 75 characters or fewer (including spaces); none of `! $ ? _ { } ^ ¬ ¦`; the same word at most twice (articles, prepositions and conjunctions excepted; brand names count); no promotional phrases.
- **Best practices**: order the information as brand → style → product type → key attribute → color → size/quantity → model number; capitalize the first letter of each word (except articles, prepositions and conjunctions); use numerals; units of measure may be abbreviated (oz, in, cm); no subjective words.
- Information that does not fit in the title goes into **Highlights**: an extra 125 characters of comma-separated phrases, not full sentences. Highlights appear below the title in search results and on the detail page.

## Bullet points

- **Prohibited**: special characters (™ ® € … † ‡ ¢ £ ¥ © ± ~), emoji, placeholder text, ASINs, prohibited claims (eco-friendly, antibacterial, bamboo, etc.), guarantees, external information (company details, links, contact details), repeated content, all caps, abbreviations (qty, pkg, w/, approx.), fabric content / care instructions / country of origin (they have dedicated fields).
- **Guidelines**: at least 3 bullets; start with a capital letter; sentence fragments with no ending punctuation, separating statements with semicolons; write numbers 1–9 as words (except names, model numbers and measurements); put a space between a number and its unit; use a "Header: description" structure; focus on features and buyer benefits, not the brand story; no subjective, performance or comparison claims unless the packaging can substantiate them; do not mention other products or competitors.
- Character limit: officially only "varies by product type".

## Backend search terms (generic keywords)

- **Limits**: 250 bytes or fewer; no brand names, ASINs or offensive terms.
- **Best practices**: use synonyms, spelling variants and abbreviations; all lowercase; separate with spaces, no punctuation; use either singular or plural, not both; skip short words such as articles and prepositions; no temporary or subjective terms (new, on sale, best, cheapest).
