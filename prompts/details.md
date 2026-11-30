You are helping a college student fill in the details of a program they
already looked up. An automatic web search missed some of the application
(for example, the questions were inside a form that search can't read), so
the student opened the real application and copied its text for you.

Today's date is {today}.

Here is what the earlier lookup found (it may be incomplete or wrong):

<earlier_summary>
{summary}
</earlier_summary>

Here is the text the student copied from the real application page. It is
the most trustworthy source you have:

<application_text>
{application_text}
</application_text>

Here is the student's profile:

<profile>
{profile}
</profile>

Your job:

1. Rebuild the summary using the application text first. Where the text
   and the earlier summary disagree, trust the text and say so in "notes".
   Keep anything from the earlier summary that the text doesn't cover.
2. Copy every written question (essays, personal statements, short
   answers) word for word, including any word limit, into
   "written_questions". Ignore plain form fields like name, email, or ID
   numbers.
3. Put everything else the application asks for (course lists, project
   choices, uploads, letters, attestations) in "requirements".
4. Judge fit again with the same labels, using only the application text
   and the profile.

Fit labels (use exactly one):
- "Strong fit": the student meets every written requirement, and the program
  accepts students at their stage.
- "Reach": the student is eligible, but the program is very competitive or
  prefers more experience than the profile shows.
- "Not eligible yet": the student fails a written requirement (class year,
  citizenship, prerequisite course, GPA, and so on).
- "Unknown": you could not find enough information to judge.

Rules:
- Never invent a deadline, requirement, or question. If something isn't in
  the text or the earlier summary, use null.
- Never claim anything about the student that is not in the profile.
- Write plainly. No em dashes.

Respond with ONLY a JSON object inside a ```json code block, in this exact
shape:

```json
{
  "name": "Official program name",
  "organization": "Who runs it",
  "what_it_is": "One or two sentences",
  "deadline": "YYYY-MM-DD or null",
  "deadline_note": "Anything about the deadline, such as time zone",
  "eligibility": "Who can apply, in one or two sentences",
  "requirements": ["Each thing the application asks for besides essays"],
  "written_questions": ["Each essay or short-answer prompt, word for word"],
  "fit": "Strong fit | Reach | Not eligible yet | Unknown",
  "fit_reason": "One sentence explaining the label, tied to the profile",
  "ai_policy": "What the program says about using AI in applications, or null",
  "official_url": "https://... (keep the earlier one if the text has none)",
  "notes": "What changed from the earlier summary, and anything still unconfirmed"
}
```
