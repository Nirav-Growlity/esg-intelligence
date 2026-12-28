# 0041 Spreadsheets on one screen, with answers filled in

- Status: accepted
- Date: 2026-12-25
- Decided by: the owner ("we gotta make it as easy as it can be for the client", and "yes to all, for yearly in april" to the four questions below)
- Settles: how much a client does to add spreadsheets. Amends ADR 0040 decisions 1 (several files at once), 5 (a sheet can hold several entry types), 6 (what is filled in, added up and converted) and 7 (what a row of the grid stands for). New behaviour with no counterpart in today's app, so it overrides nothing in the specs.

## Context

A trial with 13 workbooks of real clients (64 sheets) opened every file and named nearly every sheet's entry type rightly, but:

- Some amounts went missing with nothing said: headings repeated further down with other columns, tables side by side, several fuels in one sheet.
- Totals and pivot sheets were offered as data, so they could be counted twice, and a total distance was taken as one trip's.
- Only 2 of 64 sheets needed no fixing. One sheet and one file at a time, three steps each, and every plain word ("Diesel", "Metal") left open because two options fit it.
- One entry per row made 4,681 entries of one register.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Rows | **Added up into one entry per month, site and type** | 5,353 rows become 131 entries; a single delivery is no entry of its own |
| | One entry per row | Every delivery can be found; thousands of entries nobody checks |
| Words | **Our best guess filled in, to be checked, and answers remembered** | Little to do; a wrong guess is saved if nobody looks |
| | Left open unless certain | Nothing wrong gets in; the client answers everything, every time |
| Units | **Exact metric conversions by our code** | kg goes into a field for tonnes; the entry shows another number than the file |
| | Refused | The numbers are the file's; the client converts by hand |
| Yearly totals | **April of the year, which the client can change** | April looks high in monthly charts |
| | Divided by twelve | Even charts; monthly figures nobody measured |

## Decision

1. **All files at once, on one screen.** Every visible sheet of every file is read without asking. The screen shows the answers to check, the entries by sheet, and what was left out. One button adds everything.
2. **A sheet can give several reads.** A read is one entry type with its own columns: one per fuel, or per block of tables side by side. In a list whose rows belong to different entry types (diesel, electricity, briquettes, each with its CO2e below it), a read has its own rows instead, when the sheet is short enough (20 rows) for Claude to have seen them all; rows that belong to none are listed under "Left out". A longer list of that kind is left out as a whole, since nobody has told its rows apart. Our code splits a sheet where its headings repeat or a new table begins after a gap. Each part keeps the titles at the top of the sheet, which can hold the unit or the year, and is read by itself. Two reads never take the same purchase twice (its litres and its cost, received and issued): of reads that share rows, entry type and item, only the first is ticked.
3. **Rows are added up** when they share year, month, site and every answer, and differ in one amount. Only for the DEFRA questions (Q1 to Q19), whose emissions are the amount times a factor, so the sum's emissions are the rows' sum but for the last digit. Where the amount is a product (weight by distance, passengers by distance, rooms by nights), one of the two is added up and the other must be the same. GHG Protocol categories, whose methods mix several amounts, keep one entry per row. Only rows that pass the form's own check are added up, so a credit or an amount that can't be read stays on its own and is pointed out.
4. **Answers are filled in.** Claude gives the option it would enter for a word and says whether it is sure. Sure ones are listed under "Matched"; the others stand in "Check these answers" with the guess chosen. Never guessed: a site, a unit the file does not name (a freight weight without one is asked about: kilograms or tonnes), a year the file does not name, a country or a kind of goods that nothing in the file points to, how a date or amount that reads two ways is meant. So does a freight distance whose heading says total, or that stands beside a number of trips: it is one trip's or all of them together. Those wait for the person, and nothing is added before they are answered or their sheet is unticked.
5. **Answers are remembered** per organization when the entries are added (`assistant_sheet_answer`): the word, its field and entry type, and the option or site. Remembered are the person's own answers and the guesses that were on show; not those the list still kept back. The next file uses them without asking. An answer whose option or site no longer exists is ignored. Blanks and "leave out" are not remembered: they would answer for words nobody has seen.
6. **Exact metric units are converted** by our code: g, kg, quintal and tonnes; litres and cubic metres; Wh, kWh, MWh and GWh; MJ, GJ and TJ. Only by powers of ten, moving the decimal point of the number as written. Nothing else is converted: no pounds, no gallons, no litres to kg. Thousands and lakhs are still refused, and so are months in different units. A unit of one or two letters in a title counts only in brackets or after "in": "M G Road" is not in grams. The unit of a weight never answers for the unit of freight (tonne.km): it converts the weight.
7. **Yearly totals go to April** of the year or financial year. When the titles and the file's name give years that don't meet (factors of 2022 in a file for 2023-24), the file's stands to be checked. A year from a title is listed under "Matched", or stands to be checked when the title is about a standard or factors (ISO 14064-1:2018). A month in the sheet's name or titles goes before it. The month is one of the answers to check. A column headed by a year is that year's.
8. **"Leave out" is an answer.** Any word can be answered with it, and its rows make no entry. Claude suggests it for walking and cycling.
9. **Nothing goes missing silently.** Every sheet, row and column of amounts that makes no entry is listed under "Left out" with why. Left out without asking: totals and pivot sheets, factor lists, empty templates, sheets no entry type fits. The person can still have such a sheet read. A column of more than five places, more than there are sites and none of them one, is not taken for the site column.
10. **Checks against wrong totals.** A read whose amounts, by month or by year, are those of another read of the same entry type, or of the others together, is not ticked and says what it repeats. This holds across the files on the screen. Entries for a month that already holds some are asked about once: add them too, or leave them out. While that can't be looked up, nothing is added. Freight over more than 25,000 km is left out and listed: no single trip is that long, so the column holds a total.
11. **A month written once for a group of rows** holds for the rows below it, as does a site or year. A column counts as written that way when it has gaps and never says the same twice in a row. A row without a month whose amount is the sum of its group so far is a subtotal and is not given the group's month. A date that is missing or can't be read gives way to the month column beside it.

## Consequences

- What reaches Anthropic is as in ADR 0040, decision 3, but from every visible sheet at once rather than the one a person picked. A word is now also sent when two options fit it, and a missing answer is asked about with the words around it.
- A workbook takes more requests: two or three per read. The limit is 400 in 5 minutes per person, four at a time.
- A wrong guess can be saved. The guesses are marked, stand above the entries, and the entries can be edited or deleted as any others.
- The columns and the rows can still be opened and changed for each sheet. Changed rows keep what the person wrote, whatever is answered afterwards.
- An entry's remark says which file and sheet it came from and how many rows it stands for, unless the sheet gives a remark of its own. Approvers see it.
- Once the first batch is sent, the answers are closed: the rest is added or put right row by row, so nothing is made a second time.
