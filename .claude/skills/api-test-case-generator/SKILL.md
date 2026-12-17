---
name: "api-test-case-generator"
description: Generate API test cases from a cURL request and deliver them as an Excel workbook (Google Sheets compatible) in the team's QA test case template, with positive, negative, boundary, Bearer/JWT auth and schema checks per endpoint and a Priority column (Critical/High/Medium/Low) that puts must-not-miss cases first. Use this skill whenever the user pastes a cURL or endpoint and asks for API test cases, test scenarios, a test case sheet, or API test coverage, or says things like "write test cases for this API", "generate TCs for this endpoint", or "make the API test sheet", even if they don't name the skill or Excel.
---

# API Test Case Generator

Turn one or more cURL requests into a complete, prioritised set of API test cases and render them into the team's Excel template. Each endpoint gets its own sheet.

The people using this are QA engineers who will execute these cases by hand or automate them. They need every case to be **executable and checkable**: a tester has to know exactly what to send and exactly what counts as a pass. A case that only says "verify proper error handling" wastes their time, so it doesn't belong in the sheet.

## Workflow

### 1. Parse the cURL

Extract the following for each cURL:
- method and full URL
- path params and query params
- headers, especially `Authorization: Bearer …` and `Content-Type`
- the request body: each field, its type as sent, and whether it's nested or an array

Never copy a real token, password or API key from the cURL into the workbook. Use placeholders such as `<VALID_TOKEN>`, `<EXPIRED_TOKEN>`, `<ADMIN_TOKEN>` and `<USER_PASSWORD>`, and say in the Precondition how to get them.

### 2. Ask for what the cURL can't tell you, then stop

A cURL shows the request but not the response. Schema checks can't be written honestly without one, so **if the user hasn't given a sample response, ask for it before generating anything**. Ask once, in a single message, covering every endpoint that's missing information:

- a sample **success response** (body + status code) — required
- a sample **error response** (helps assert the error body format) — optional
- any known **field rules**: required/optional, min/max length, numeric ranges, allowed enum values, uniqueness — optional
- if the cURL has **no `Authorization` header**: whether the endpoint is meant to be public. If it is, the Auth scenario checks that it works without a token and isn't broken by a junk token. If it isn't, the missing header is itself a Critical case to test.
- if **roles or ownership** matter (admin-only, user-owned resources) and the cURL doesn't make it clear: which roles exist

If the user says the field rules aren't documented, keep going. Write the boundary cases against the limits you can observe (empty, 1 char, very long string, 0, negative, type max), and give an expected result that names the API's normal validation response from their error sample. Collect anything that needs dev confirmation, such as an undocumented limit or unknown error wording, for the delivery message (step 6). **Remarks stays blank**: that column belongs to the tester.

Don't invent response fields, limits or business rules. If something can't be known, ask or list it as an open question.

### 3. Design the test cases

Group the cases into **scenarios**. A scenario is one behaviour under test, named in Title Case, such as "Order Access Control" or "Create User Required Fields". Each scenario belongs to exactly one category: Positive, Negative, Boundary, Auth or Schema. Every endpoint must have at least one scenario in each category.

Use the coverage checklist below. Include an item only when it applies to this endpoint. For example, a GET with no body gets no "invalid JSON body" case.

#### Coverage checklist

**Positive**
- Happy path with all required fields → expected success code, with the key response fields and values asserted *(Critical)*
- Happy path with required + optional fields *(High)*
- Each meaningful variant the API supports: each enum value, filter or sort param, pagination param *(High–Medium)*
- For create/update: a follow-up GET shows the data was actually persisted *(Critical for create/update)*

**Negative**
- Each required field missing, one case per field → 400 or 422 *(Critical)*
- Wrong data type for each field (string in a number field, object in a string field) *(High)*
- Invalid format: email, date, UUID, phone *(High)*
- Invalid enum value *(High)*
- Malformed JSON body; wrong or missing `Content-Type` *(High)*
- Non-existent resource ID in path → 404 *(Critical for ID-based endpoints)*
- Duplicate create of a unique resource → 409 or the API's documented code *(Critical when uniqueness exists)*
- Unsupported HTTP method on the same URL → 405 *(Medium)*
- Injection-style input in string fields (`' OR 1=1--`, `<script>alert(1)</script>`) → rejected or stored escaped, never executed and never a 500 *(High)*

**Boundary**: for each constrained field, test both sides of every limit
- min-1, min, max, max+1 for lengths and numeric ranges *(High; Critical when the limit protects money, quantity or security, such as amount, quantity or password length)*
- empty string, whitespace-only, null *(High)*
- zero, negative numbers, very large numbers *(High)*
- empty array and array at its maximum size *(Medium)*
- pagination edges: page 0, last page, page past the end, limit 0, limit above the maximum *(Medium)*

**Auth (Bearer / JWT)**
- No `Authorization` header → 401 *(Critical)*
- Expired token → 401 *(Critical)*
- Invalid or tampered token (signature changed) → 401 *(Critical)*
- Malformed header: `Bearer` with no token, wrong scheme such as `Basic`, or token without the `Bearer ` prefix → 401 *(High)*
- Valid token but insufficient role → 403 *(Critical when roles exist)*
- Accessing another user's resource with your own valid token (IDOR) → 403 or 404, and never the other user's data *(Critical for user-owned resources)*
- Token of a deleted or disabled user → 401 *(Medium)*

**Schema** (built from the sample response)
- Success response has every expected field with the correct type, and required fields are not null *(Critical)*
- `Content-Type: application/json` in the response *(High)*
- No sensitive fields leak (password, hash, internal IDs, tokens of other users) *(Critical)*
- Error response body follows the error format from the sample, e.g. `{ "message": string, "code": string }` *(High)*
- Arrays contain items with a consistent shape; dates are in the format the sample uses *(Medium)*

**Medium and Low coverage**: every endpoint gets these too, after the Critical and High cases. They catch the edge behaviour that slips through when only the core is tested. Pick the ones that apply; each must still be concrete and checkable, so don't add filler to reach a count.
- *Medium*
  - the same request sent twice in a row (double-click or retry), with the documented result: accumulates, is idempotent, or returns 409
  - empty JSON body `{}`
  - very long string in an ID or text field (e.g. 300 characters) → 400 or 404, never 500
  - number above the 32-bit integer limit (`2147483648`) → 400, never 500
  - unsupported HTTP method on the same URL → 405
  - token of a disabled or deleted account → 401
  - pagination edges, array size limits, date formats
- *Low*
  - body fields sent in a different order → same success result
  - `Content-Type: application/json; charset=utf-8` accepted
  - unknown extra field in the body is ignored and not echoed back
  - lowercase header name (`authorization`) accepted, since HTTP header names are case-insensitive
  - exact error message wording, when the wording is documented

#### Priority rules

The Priority column exists so that the cases that must never be missed are obvious and get executed first. Assign it by asking "what breaks for users or the business if this is wrong in production?"

| Priority | Meaning | Typical cases |
|---|---|---|
| **Critical** | A miss means a security hole, data loss or corruption, a broken core flow, or a contract break for consumers | happy path, required fields, every 401 case, 403/IDOR, persistence check, success schema, sensitive data leak, money/quantity limits |
| **High** | A miss means wrong data accepted or bad error handling a user will hit | type/format validation, most boundaries, optional fields, error schema, injection input |
| **Medium** | Less likely paths that still cause bugs or server errors | repeated request, empty body, very long strings, integer overflow, 405, disabled user, pagination edges |
| **Low** | Robustness and cosmetic checks | field order, charset in Content-Type, unknown extra fields, header-name casing, exact message wording |

Within each sheet, order scenarios so the Critical-heavy ones come first. The usual order is Positive, Auth, Negative, Schema, Boundary. Within a scenario, put cases in priority order.

#### Writing each test case

Every case has to pass all of these checks. If it can't, rewrite it or drop it.

- **Title starts with "Verify if"**, e.g. "Verify if a request without the Authorization header is rejected", or "Verify if the order is returned when the owner requests it".
- **One condition per case.** "Missing email" and "missing password" are two cases, not "missing required fields".
- **Concrete test data.** Write the actual value or JSON that is sent, e.g. `{"email": "", "password": "Test@1234"}`. "Invalid data" is not test data.
- **Expected result is one concrete sentence stating the outcome**: the status code plus the exact values or state to check. Don't give reasons (no "because…", "since…", "due to…"). The title and test data already say what is being tested, and the tester only needs to know what to compare. If one sentence would get too long, split it into two sentences, never more.
  - Bad: `401 Unauthorized` (bare code, not a sentence)
  - Bad: `The API rejects the request because no token is sent and returns 401 Unauthorized.` (gives a reason)
  - Good: `The API returns 401 Unauthorized and no item is added to any cart.`
  - Good (long, split in two): `The API returns 201 Created with productId "PRD-501", quantity "2" and lineTotal "3798". The cartTotal is "3798" in currency "NPR".`
- **Whatever is inside "double quotes" is bold, wherever the quotes are used**: Test Case Title, Precondition, Test Data, Test Steps and Expected Result. Use quotes for the important exact values (IDs, field values, error codes, messages) so the tester's eye lands on what to compare. Don't put whole sentences in quotes, and keep quotes balanced.
- If the exact error message isn't known, assert the field or shape instead, e.g. `body.error.field is "email"`, and add the wording question to the open questions in step 6.
- **No filler words** in titles or expected results: "properly", "appropriate", "correctly", "as expected", "valid response", "works fine", "etc."
- **No duplicates.** Two cases that send equivalent data and expect the same outcome collapse into one.
- **Numbered steps.** Write steps a tester can follow, e.g. `1. Send POST /v1/auth/login with Test Data body and header Authorization: Bearer <VALID_TOKEN>  2. Capture status and body`.
- **Reuse identical text** for Precondition, Test Data and Test Steps when consecutive cases in a scenario really share it. The script merges identical consecutive cells within a scenario, which keeps the sheet clean.

### 4. IDs and naming

IDs come from the **initials of the scenario title**. Take the first letter of each word, skipping small words (a, an, the, of, for, and, or, with, by, to, in, on, at, via).

- **Scenario ID**: `TS_<INITIALS>_01`, e.g. Order Access Control → `TS_OAC_01`
- **Test case IDs**: `TC_<INITIALS>_01`, `TC_<INITIALS>_02`, … numbered within the scenario, e.g. `TC_OAC_01`, `TC_OAC_02`
- **Uniqueness**: IDs must be unique across the whole workbook. If two scenarios would share initials (e.g. "Order Response Schema" on two sheets), make the titles more specific until they differ, e.g. "Order Detail Response Schema" (ODRS) and "Order List Response Schema" (OLRS). Don't add arbitrary letters; the ID should always be readable back to its title.
- **Sheet name**: `<METHOD> <short path>`, at most 31 characters, with none of `[]:*?/\`, e.g. `POST auth-login`, `GET orders-id`.

### 5. Build the workbook

Write the cases to a JSON file in the shape documented at the top of `scripts/build_workbook.py`, then run the script with the output path chosen as follows:

- **Running in a terminal or VS Code** (Claude Code, with a project folder open): save the file in a folder named `Test Case` at the root of the project (the main working directory). Pass the path as `"Test Case/<Name> API Test Cases.xlsx"`. The script creates the folder if it doesn't exist.
- **Running in the Claude app** (no project folder): save the file in the working directory and send it to the user.

```bash
python <skill-dir>/scripts/build_workbook.py cases.json "Test Case/<Name> API Test Cases.xlsx"
```

The script validates the data before building.
- **Errors** (it stops): missing fields, a title not starting with "Verify if", a bad priority or category, IDs that don't follow the initials pattern, duplicate IDs, an invalid sheet name.
- **Warnings**: a category missing for an endpoint, no Critical cases, no Medium or no Low cases, an expected result with no status code, too short to be a sentence, giving a reason ("because…") or running past two sentences, initials that don't match the title, unbalanced quotes, filler wording.

Treat every warning as something to fix, then re-run. Every sheet gets the team template:
- **Header block (A1:B7)**: Prepared By, Testing Start Date (today, centred), Testing End Date, Jira Ticket Link, Ticket Status = `In Development`, API Endpoint (method + URL), and Notes. The tester fills in the blank fields.
- **Summary (F1:G7)**: PASS, FAIL, BLOCKED, INCOMPLETE and DEFFERED are live `COUNTIF`s over the Test Status column, so the counts update as the tester picks statuses. TOTAL counts the test cases.
- **Features to be Tested**: one row per scenario, with the same text as the Test Scenario column, and a Status dropdown of Complete / Incomplete.
- **Test case table**: Test Scenario ID, Test Scenario, Test Case ID, Test Case Title, Priority, Precondition, Test Data, Test Steps, Expected Result, Actual Result, Test Status, Remarks.
  - Test Case ID values are centred horizontally and vertically. Test Case Title values are left-aligned and vertically centred. Priority values are centred horizontally and vertically.
  - Priority is colour-coded.
  - Test Status starts empty, with a PASS / FAIL / BLOCKED / INCOMPLETE / DEFFERED dropdown.
  - Remarks is blank.
  - Identical consecutive cells in Test Scenario ID, Test Scenario, Precondition, Test Data and Test Steps are merged within each scenario. Test Scenario ID and Test Scenario are always one merged cell per scenario, running from its first test case (e.g. TC_APC_01) to its last. The text is centred both horizontally and vertically. Merged cells have no inner row borders, so each one reads as a single cell in Excel, Google Sheets and LibreOffice. Merged Precondition, Test Data and Test Steps cells are top-left aligned.
  - Text inside double quotes is bold in every column, merged cells included (the quote marks themselves stay regular). It is written as standard rich text (shared strings with full font info), which Excel and Google Sheets both show.
  - Long Precondition and Expected Result text automatically starts a new line after each sentence or clause (`.` / `;`) inside the same cell, with no extra rows. So write normal sentences and don't add line breaks yourself.
  - Row heights are set from the text length, so wrapped lines are visible without resizing.

Everything carries over when the file is imported into Google Sheets.

### 6. Deliver

Send the .xlsx file, or in a terminal or VS Code say where it was saved (`Test Case/<file>`). In the reply, keep it short:
- the number of test cases per endpoint, split by priority (Critical / High / Medium / Low)
- the Critical cases listed by ID and title, so the user can spot-check the must-not-miss set
- the open questions for the dev team, such as undocumented limits, unknown error wording, or 403 vs 404. These go here because Remarks stays blank.
