# Connect BrandGuard to Microsoft 365

These are designer instructions for two cloud flows and an optional notification. The topic file is source for the topic editor. This folder is not a Power Platform solution import. You need a tenant with the relevant licenses, connections, permissions and an agent-flow-compatible environment. The dependent connections and flow IDs must be created there. No credentials are bundled.

Use only the fictional sample. The local restricted-data check occurs **after** any content sent from Copilot enters Microsoft 365. The marker checks are incomplete. Keep the demo private. The person with write access to Decisions can affect review status. Do not expose this as a production approval control.

## A. Set up the exchange

1. On Windows, create a private **BrandGuardDemo** folder in a synced OneDrive for Business folder. Mark it available offline. Keep the project itself outside OneDrive.
2. Stop app.py. Run `py -3 configure.py` from the project directory. Paste the absolute local path to BrandGuardDemo. The script creates Incoming, Queue, Decisions and Results and saves local.json (excluded from Git). Restart the app. Integrations will say “Exchange folder configured”. Check OneDrive online to verify that the folders actually sync.
3. The worker polls every eight seconds while app.py runs. It checks files ending in .json. Each filename is processed once per folder. Use a new GUID for every submission, including a retry after an error. Start each demo database with a fresh folder.
4. To rehearse without a tenant, use a private local folder instead of OneDrive. Run `python demo.py` for a completely isolated example of the same exchange.

## B. Set up the Copilot Studio agent

1. At https://copilotstudio.microsoft.com create a private, authenticated agent **BrandGuard**. Choose an authoring experience supporting topics and agent flows. Paste instructions.txt into Instructions.
2. Create a private SharePoint page called BrandGuard Approved Copy. Paste the text of Approved-copy.txt and add that page as a knowledge source. Alternatively use the text in a supported knowledge document. If possible restrict generative answers to this knowledge. The Python rules use the local files in knowledge/. Keep both sources consistent manually. After editing local facts run `python sources.py` and update SharePoint.
3. Ask the agent to check “Atlas guarantees 100% accuracy and reduces operational costs by 90%.” It should cite AT-01 and AT-02, retain the pilot scope and avoid claiming cost savings. Ask about Orbit and check that no Atlas numbers appear.
4. Add a blank topic **Submit marketing copy**. Open the topic code editor, paste BrandGuard.topic.yaml and save. This topic collects a product, title and final text, asks for confirmation and stops at a placeholder until you connect Flow 1. If your environment rejects the YAML, create three Text questions followed by a Yes/No question visually. On No, end without a tool call.
5. The conversation can offer free-form advice. Only the exact approved English wording is eligible for the automated queue. Use the standard sample in sample.json to test the positive path.

## C. Flow 1 — SubmitBrandGuard

In the confirmed Yes branch add a new agent flow tool in Copilot Studio.

1. Use **When an agent calls the flow**. Add three required text inputs named product, title, body, in this order.
2. Add **Compose**, rename it Payload. Use the expression below if the trigger's internal input keys are text, text_1, text_2. Check the trigger code view and use your actual internal keys or corresponding dynamic values if different. Object construction preserves quotes and newlines.

```
setProperty(setProperty(setProperty(json('{}'),'product',toLower(trim(triggerBody()?['text']))),'title',triggerBody()?['text_1']),'body',triggerBody()?['text_2'])
```

3. Add **OneDrive for Business → Create file** in /BrandGuardDemo/Incoming. Name expression `concat(guid(),'.json')`. File content expression `string(outputs('Payload'))`. Keep the destination fixed. Do not let the agent choose a folder.
4. **Respond to the agent** with Text output receipt using the file name dynamic value returned by Create file. Save and publish the flow. Do not wait for human approval in this flow.
5. Bind the tool to the confirmed branch. Set product = Topic.Product, title = Topic.Title, body = Topic.Copy. Replace the test placeholder with “Request file created” and the receipt variable only after success. No means no file.
6. Verify Incoming contains a JSON object matching incoming.schema.json. Refresh Integrations to see the receipt. An eligible submission creates a Queue file. Unsupported wording goes directly to Results with Changes requested. Invalid or restricted submissions are rejected with a local log entry only. Files already sent to OneDrive must be managed separately.

## D. Flow 2 — BrandGuardReview

At https://make.powerautomate.com create an automated cloud flow, using the same account.

1. **OneDrive for Business → When a file is created (properties only)**. Select /BrandGuardDemo/Queue, no subfolders. Add a condition that File name ends with .json. Continue only on Yes. If your sync client presents renames as moves, test this trigger with an actual synchronized file. Confirm flow history before resubmitting to avoid duplicate notifications.
2. **Get file content** with the file identifier. Add **Parse JSON**, rename it ReviewData. Use file content and queue.schema.json. If the connector presents a binary wrapper, name the read action ReadFile and use `json(base64ToString(body('ReadFile')?['$content']))` for the Parse JSON input.
3. **Approvals → Start and wait for an approval**, rename it EditorialApproval. Select Approve/Reject, first to respond. Use your own fixed test account. Title = title from ReviewData. Details = product, body, evidence and id. Include a link to the approved SharePoint page. Read the draft in context before deciding.
4. Add **Compose** named DecisionData. Use this expression. Confirm the outcome value for your approval type. All unexpected outcomes take the changes-requested path.

```
setProperty(setProperty(setProperty(json('{}'),'id',body('ReviewData')?['id']),'decision',if(equals(body('EditorialApproval')?['outcome'],'Approve'),'Approved','Changes requested')),'comment',take(if(empty(first(body('EditorialApproval')?['responses'])?['comments']),'Reviewed via Microsoft Approvals',first(body('EditorialApproval')?['responses'])?['comments']),650))
```

5. **OneDrive for Business → Create file** in /BrandGuardDemo/Decisions. Use `concat(guid(),'.json')` and `string(outputs('DecisionData'))`. This is the decision input for the Python worker. It applies the decision only to a pending Microsoft record. Changed evidence forces re-review.
6. Wait for sync, then refresh Review history. Results contains the final status, ID, title, review comment and issue categories. It omits the body. Rejected drafts can be revised locally or submitted again from the agent. Only local Revise draft creates a parent link.

## E. Optional status log and notification

Create a third automated flow on new .json files in Results. Get file content and use Parse JSON with results.schema.json. Create a SharePoint item in a private BrandGuard Reviews list. Map Title to title, ReviewId to id, Product to product, Outcome to status, Notes to comment, Issues to `join(body('Parse_JSON')?['issues'],', ')`. Configure ReviewId as a unique text column. Then notify your own test account via Teams or Outlook with the status and record ID. Use the final status in Results, since a human approval can be returned for changed evidence. No automatic external publishing.

## Acceptance checks

- Cancel in the topic → no file.
- Submit a fictional unsupported percentage → Changes requested, no approval invitation.
- Submit the exact sample → one approval request. Reject with a comment → history shows that comment.
- Revise locally, choose Send to review folder → one new review. Approve → Results shows Approved.
- Run a second time with a new filename but a completed decision ID → decision rejected.
- Keep screenshots of agent tool selection, flow runs and the resulting review history. Redact tenant details.

## Microsoft references

- [Topic editor](https://learn.microsoft.com/en-us/microsoft-copilot-studio/authoring-create-edit-topics)
- [Agent flows and prerequisites](https://learn.microsoft.com/en-us/microsoft-copilot-studio/advanced-flow-create)
- [OneDrive for Business operations](https://learn.microsoft.com/en-us/connectors/onedriveforbusiness/)
- [Approvals](https://learn.microsoft.com/en-us/power-automate/modern-approvals)
