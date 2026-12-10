# Design — brand, source and hazard flags (P19, item 5)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** Three kinds of word read from the masked description:
- **brand**: the liquor brand names that recur (list built from 2025 descriptions: a name seen in 5 or more 2025 cases, written before a bottle size);
- **source**: words that say the liquor came from outside the State's duty-paid supply — "NDPL", "non duty paid", and the name of another State or territory next to a liquor word;
- **hazard**: substances that make liquor or toddy dangerous, from a fixed list (for example urea, ammonia or ammonium compounds, alum, battery or cell powder, chloral hydrate, diazepam, alprazolam, methanol or methyl alcohol, "spurious", "adulterated").

**Rules, fixed here.** Lists are built from 2025 descriptions only and frozen before 2026 is counted. A word after "no", "not" or "without" does not count. Narrative descriptions lose brand words to masking (P18b); this lowers brand counts and is stated.

**Hand check.** 50 flagged 2025 cases (random, seed 20261210; source and hazard flags first, then brands, in proportion) are read from the masked descriptions and classed *right* or *misread*. Bar, the same proportion as P18: if more than 10 of 50 are misread, that kind of flag is switched off by default.

**2026, once.** Counts per kind with the frozen lists.

**Limits.** A flag says a word is in the description. It is not a laboratory result.

**Outcome (P19b).** In the hand check 4 of 17 source flags were misread (24%, above the 20% line): the brand word "Kerala" read as a State (3) and "for sale in Andhra Pradesh only" read as another State (1). The source flag is off and stays off: the register's offence type already marks non-duty-paid liquor, so the flag adds little and its list was not changed after the check.
