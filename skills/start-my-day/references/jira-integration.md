# Jira Integration via Atlassian MCP

The gather scripts print a ready-to-use JQL query (deduplicated ticket keys from git
branches, commit messages, PR/MR titles, and `HANDOFF.md` files). Live Jira state is
fetched through the Atlassian MCP server — never scraped or hardcoded.

## Resolving the cloudId (never hardcode it)

The Atlassian cloud/site ID must be resolved at runtime per session:

```javascript
const resources = await tools.atlassian.getAccessibleAtlassianResources();
// Pick the site you want (usually the first/only one):
const cloudId = resources[0].id;
```

Cache it for the rest of the session and pass it explicitly on every call.

## Querying with minimal field mapping

Call `searchJiraIssuesUsingJql` directly in Code Mode — skip `search({...})` tool
discovery. Request only the fields the dashboard needs, and map the response to a
minimal shape before returning it, so 20k+ tokens of Jira metadata never enter the
conversation context:

```javascript
const res = await tools.atlassian.searchJiraIssuesUsingJql({
  cloudId,
  jql: "<JQL printed by the gather script>",
  fields: ["summary", "status", "priority", "resolution"]
});
return res.issues.map(i => ({
  key: i.key,
  summary: i.fields.summary,
  status: i.fields.status?.name,
  priority: i.fields.priority?.name,
  resolution: i.fields.resolution?.name
}));
```

## Default JQL

When the script finds no ticket keys:

```text
assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC
```

For weekly rollups:

```text
assignee = currentUser() AND updated >= -7d ORDER BY updated DESC
```

## Link format

Plain, full, unshortened URLs — `<jira_base_url from config.toml>/browse/KEY-123` —
so links survive copy-paste into docs without broken markdown anchors.
