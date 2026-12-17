---
name: "ui-test-case-generator"
description: Generate manual web UI functional test cases from a user story, acceptance criteria or a Jira ticket, and deliver them as an Excel workbook (Google Sheets compatible) in the team's QA test case template. Each feature gets positive, negative, boundary, UI/UX & validation-message, access/roles & session, and accessibility checks (all run on desktop Chrome), with a Priority column (Critical/High/Medium/Low) that puts must-not-miss cases first. Use this skill whenever the user shares a user story, acceptance criteria, a Jira ticket key or link, or a feature description and asks for test cases, test scenarios, a test case sheet or manual/functional/UI test coverage, e.g. "write test cases for DP-123", "generate TCs for this story", "make the test case sheet for the coupon feature". Even if they don't name the skill or Excel. For API endpoints or cURL requests, use api-test-case-generator instead.
---

# UI Test Case Generator

Turn a user story, acceptance criteria or Jira ticket into a complete, prioritised set of manual web UI test cases. They're rendered onto **one sheet** in the team's Excel template.

**All test cases are for desktop Chrome (latest version).** Don't write cases for Firefox, Safari, Edge, mobile or responsive sizes, and don't repeat a flow per browser.

The people using this are QA engineers who execute these cases by hand in a browser, and sometimes automate them later. They need every case to be **executable and checkable**: a tester has to know exactly which page to open, what to click or type, and what they should see. A case like "verify the form works properly" wastes their time, so it doesn't belong in the sheet.

## Workflow

### 1. Read the requirement

**From a Jira ticket** (key such as `DP-123`, or a browse link): read it with whatever Jira tool this session has. With the Atlassian connector, call `getAccessibleAtlassianResources` for the cloud ID, then `getJiraIssue` with the key.
- Take the summary, description, acceptance criteria, and any attached designs or comments that clarify behaviour. Don't put the ticket link in the workbook: the Jira Ticket Link row stays blank for the tester.
- If no Jira tool is available, ask the user to paste the story and acceptance criteria.

**From pasted text**: take the user story and every acceptance criterion as written.

**Make a list of what's being tested**: the pages and screens, every input field, buttons and links, the success and failure outcomes, roles, and anything the acceptance criteria promise. Each acceptance criterion must end up covered by at least one Critical or High case.

Never copy real passwords or personal data into the workbook. Use placeholders such as `<ADMIN_USER>`, `<CUSTOMER_USER>` and `<VALID_PASSWORD>`, and say in the Precondition which kind of account is needed.

### 2. Ask for what the story doesn't say, then stop

Boundary, validation and access cases can't be written honestly from guesses. **If any of the following is missing, ask before generating anything.** Ask once, in a single message that lists only what is actually missing:
- **field rules**: required or optional, min/max length, allowed characters and formats, numeric ranges, date limits, file type and size limits
- **exact validation and success messages** shown to the user (e.g. "Coupon code is required")
- **roles** that can and can't use the feature, and what someone without access should see (hidden button, error page, redirect to login)
- **business rules** the story implies but doesn't spell out (e.g. one coupon per order, coupon expiry)

If the user says something isn't decided, keep going. Write the case against what can be observed, and list the open question in the delivery message (step 6). **Remarks stays blank**: that column belongs to the tester.

Don't invent messages, limits or rules. If something can't be known, ask or list it as an open question.

### 3. Design the test cases

Group the cases into **scenarios**. A scenario is one behaviour under test, named in Title Case, such as "Apply Coupon Code" or "Coupon Field Validation". Each scenario belongs to exactly one category:

| Category | Covers |
|---|---|
| `Positive` | happy paths and valid variants |
| `Negative` | invalid input and invalid actions |
| `Boundary` | limits of every constrained field |
| `UI` | UI/UX and validation messages |
| `Access` | roles, login state, session |
| `Accessibility` | keyboard, screen reader, focus, zoom |

Every feature must have at least one scenario in each category.

Use the coverage checklist below. Include an item only when it applies to this feature. For example, a read-only page gets no "required field empty" case.

#### Coverage checklist

**Positive**
- Happy path for each acceptance criterion, completed end to end → the success state the story promises (message, redirect, updated data) *(Critical)*
- The result persists: it is still there after a page refresh, and after logging out and back in *(Critical when data is saved)*
- Optional fields filled as well as required ones *(High)*
- Each alternative valid path: each option in a dropdown or radio group, each valid entry point to the feature *(High–Medium)*

**Negative**
- Each required field left empty, one case per field → the exact validation message, and the action does not complete *(Critical)*
- Invalid format in each formatted field: email, phone, date, URL, code *(High)*
- Duplicate or conflicting data where uniqueness exists, e.g. an already-registered email or an already-applied coupon *(Critical when uniqueness exists)*
- Business-rule violations from the story, e.g. an expired coupon or a minimum order value not met *(Critical)*
- Script or HTML typed into text fields (`<script>alert(1)</script>`) → shown as plain text, never executed *(High)*
- Double-clicking the submit button → only one record or action is created *(Medium)*
- Browser Back after a successful submit → no duplicate submission and no stale form *(Medium)*

**Boundary**: for each constrained field, test both sides of every limit
- min-1, min, max, max+1 for lengths and numeric ranges *(High; Critical when the limit protects money, quantity or security)*
- empty, whitespace-only, leading and trailing spaces *(High)*
- dates: today, yesterday, tomorrow, and the earliest and latest allowed *(High when dates are limited)*
- file upload: allowed type at max size, max size + 1, disallowed type *(High when uploads exist)*
- special characters, unicode and emoji in text fields *(Medium)*

**UI / UX & validation messages**
- Exact text of each validation and success message, where it appears, and when it clears *(High)*
- Required fields are marked, e.g. with an asterisk, and labels and placeholders match the design or story *(Medium)*
- Button states: disabled until the form is valid, if specified, and showing a loading state while submitting *(High)*
- Links and buttons lead to the right page *(High)*
- Page title and headings *(Low)*
- Text doesn't overflow or overlap at standard desktop sizes (1366 and 1920 px wide) *(Low)*

**Access / roles & session**
- Logged-out user opening the page URL directly → redirected to login *(Critical when login is required)*
- User without permission: the feature is hidden or blocked, including when they open the URL directly *(Critical when roles exist)*
- Each permitted role can complete the main flow *(High)*
- Session expired mid-form: submitting leads to login and no data is saved without auth *(Medium)*
- After logout, browser Back doesn't show protected data *(High)*
- Same feature open in two tabs: the second tab reflects changes after refresh *(Low)*

**Accessibility**
- The whole flow can be completed with the keyboard only (Tab, Shift+Tab, Enter, Space), in a logical focus order *(Medium)*
- A visible focus indicator on every interactive element *(Low)*
- Fields have labels a screen reader announces, and errors are announced or linked to their field *(Medium)*
- Page usable at 200% browser zoom *(Low)*

#### Priority rules

The Priority column exists so that the cases that must never be missed are obvious and get executed first. Assign it by asking "what breaks for users or the business if this is wrong in production?"

| Priority | Meaning | Typical cases |
|---|---|---|
| **Critical** | A miss means a broken core flow, wrong or lost data, money errors, or someone accessing what they shouldn't | each acceptance criterion's happy path, required fields, persistence, business rules, logged-out and role access |
| **High** | A miss means wrong data accepted or a confusing experience most users will hit | format validation, most boundaries, exact messages, button states, permitted roles |
| **Medium** | Less likely paths that still cause bugs | double submit, browser Back, session expiry, special characters, keyboard-only use, screen reader |
| **Low** | Polish and robustness | page title, layout overflow, focus indicator, zoom, two tabs |

Every feature gets Medium and Low cases too, after the Critical and High ones. Pick only the ones that apply, and don't add filler to reach a count.

Order scenarios so the Critical-heavy ones come first. The usual order is Positive, Access, Negative, UI, Boundary, Accessibility. Within a scenario, put cases in priority order: Critical, High, Medium, Low.

#### Writing each test case

Every case has to pass all of these checks. If it can't, rewrite it or drop it.
- **Title starts with "Verify if"**, e.g. "Verify if an expired coupon code is rejected".
- **One condition per case.** "Empty email" and "empty password" are two cases.
- **Concrete test data.** Write the exact values typed or selected, e.g. `Coupon code: SAVE10`, `Email: (blank)`. "Invalid data" is not test data.
- **Fake, American-style personal data.** Every name, address, phone number, email and amount in the sheet is made up and US-style, never Nepali or another real person's. Use:
  - names such as `John Carter` or `Emily Johnson`
  - US addresses, e.g. `742 Evergreen Terrace, Springfield, IL 62704`
  - US phone numbers in the reserved fictional range `(555) 010-0100` to `(555) 010-0199`
  - emails at `example.com`, e.g. `emily.johnson@example.com`
  - amounts in US dollars, e.g. `$1,800.00`
  - dates as MM/DD/YYYY, unless the story says the app uses another format

  Do this even if the story's own examples use other locations or currencies, unless the user says the app only supports them.
- **Numbered steps that start with the action on the page.** Don't make the first step "Open <URL>" or "Go to the page". Say which page the tester is on in the Precondition (e.g. `Logged in as <CUSTOMER_USER> and on the Cart page`), then write the actions in order, e.g. `1. Enter Test Data in the "Coupon code" field  2. Click "Apply"`. Typing a URL is a step only when the URL itself is what's being tested, such as a logged-out user opening a protected page directly.
- **Expected result is one concrete sentence stating what the tester should see.** Give the message text, the page they land on, or the value shown. Don't give reasons (no "because…", "since…", "due to…"). If one sentence would get too long, split it into two sentences, never more.
  - Bad: `Error is shown properly.`
  - Bad: `The coupon is rejected because it has expired.` (gives a reason)
  - Good: `The message "This coupon has expired" appears below the field and the order total stays "$2,000.00".`
- **Whatever is inside "double quotes" is bold, wherever the quotes are used**: Test Case Title, Precondition, Test Data, Test Steps and Expected Result. Use quotes for the important exact values (messages, field values, totals, page and button names) so the tester's eye lands on what to compare. Keep quotes balanced.
- **No filler words** in titles or expected results: "properly", "appropriate", "correctly", "as expected", "works fine", "etc."
- **No duplicates.** Two cases that do the same thing and expect the same outcome collapse into one.
- **Reuse identical text** for Precondition, Test Data and Test Steps when consecutive cases in a scenario really share it. The script merges identical consecutive cells within a scenario.

### 4. IDs and naming

IDs come from the **initials of the scenario title**. Take the first letter of each word, skipping small words (a, an, the, of, for, and, or, with, by, to, in, on, at, via).
- **Scenario ID**: `TS_<INITIALS>_01`, e.g. Coupon Field Validation → `TS_CFV_01`
- **Test case IDs**: `TC_<INITIALS>_01`, `TC_<INITIALS>_02`, … numbered within the scenario
- **Uniqueness**: IDs must be unique in the workbook. If two scenarios would share initials, make the titles more specific until they differ. Don't add arbitrary letters.
- **Sheet name**: the ticket key plus a short feature name, e.g. `DP-123 Apply Coupon`, at most 31 characters, with none of `[]:*?/\`. With no ticket, use the feature name alone.

### 5. Build the workbook

Write the cases to a JSON file in the shape documented at the top of `scripts/build_workbook.py`, then run the script with the output path chosen as follows:
- **Running in a terminal or VS Code** (Claude Code, with a project folder open): save the file in a folder named `Test Case` at the root of the project (the main working directory). Pass the path as `"Test Case/<Feature> Test Cases.xlsx"`. The script creates the folder if it doesn't exist.
- **Running in the Claude app** (no project folder): save the file in the working directory and send it to the user.

```bash
python <skill-dir>/scripts/build_workbook.py cases.json "Test Case/<Feature> Test Cases.xlsx"
```

The script validates the data before building.
- **Errors** (it stops): missing fields, a title not starting with "Verify if", a bad priority or category, IDs that don't follow the initials pattern, duplicate IDs, an invalid sheet name.
- **Warnings**: a category with no scenario, a priority with no cases, a first step that only opens a URL, an expected result that is too short, gives a reason or runs past two sentences, initials that don't match the title, unbalanced quotes, filler wording.

Treat every warning as something to fix, then re-run. The sheet uses the team template:
- **Header block (A1:B6)**: Prepared By, Testing Start Date (today, centred), Testing End Date, Jira Ticket Link (always blank, even when a ticket was given), Ticket Status = `In Development` (always), and Notes. The tester fills in the blank fields.
- **Summary (F1:G7)**: PASS, FAIL, BLOCKED, INCOMPLETE and DEFFERED are live `COUNTIF`s over the Test Status column, and TOTAL counts the test cases.
- **Features to be Tested**: one row per scenario, with the same text as the Test Scenario column, and a Status dropdown of Complete / Incomplete.
- **Test case table**: Test Scenario ID, Test Scenario, Test Case ID, Test Case Title, Priority, Precondition, Test Data, Test Steps, Expected Result, Actual Result, Test Status, Remarks.
  - Test Scenario ID and Test Scenario are one merged cell per scenario, from its first test case to its last, centred both horizontally and vertically, with no inner row borders.
  - Merged Precondition, Test Data and Test Steps cells are top-left aligned.
  - Test Case ID values are centred horizontally and vertically. Test Case Title values are left-aligned and vertically centred. Priority values are centred horizontally and vertically.
  - Priority is colour-coded.
  - Test Status starts empty, with a PASS / FAIL / BLOCKED / INCOMPLETE / DEFFERED dropdown.
  - Remarks is blank.
  - Text inside double quotes is bold in every column, merged cells included (the quote marks themselves stay regular).
  - Long Precondition and Expected Result text starts a new line after each sentence or clause inside the cell.
  - Row heights fit the text.

Everything carries over when the file is imported into Google Sheets.

### 6. Deliver

Send the .xlsx file, or in a terminal or VS Code say where it was saved (`Test Case/<file>`). In the reply, keep it short:
- the total number of test cases, split by priority (Critical / High / Medium / Low)
- which acceptance criteria map to which Critical cases, so the user can see nothing was missed
- the open questions for the product owner or developer: undecided messages, limits or rules. These go here because Remarks stays blank.
