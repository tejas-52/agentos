window.AGENTOS_SNAPSHOT = {
 "agents": [
  {
   "name": "Jelly",
   "role": "tester",
   "color": "#FF6F91"
  },
  {
   "name": "Mochi",
   "role": "researcher",
   "color": "#F7B39B"
  },
  {
   "name": "Nimbus",
   "role": "deployer",
   "color": "#8CC4FF"
  },
  {
   "name": "Pixel",
   "role": "coder",
   "color": "#4F5BF5"
  },
  {
   "name": "Sprout",
   "role": "writer",
   "color": "#7CCB4E"
  }
 ],
 "memories": [
  {
   "id": "m_7070d767de",
   "task": "t_research",
   "text": "38% of support tickets this quarter ask for dark mode, mostly from night-shift users",
   "kind": "insight",
   "subject": "dark-mode",
   "attribute": "demand",
   "value": "38% of tickets",
   "confidence": 0.85,
   "status": "active",
   "seq": 8,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "night-shift",
    "dark-mode"
   ]
  },
  {
   "id": "m_72e7bbfafe",
   "task": "t_research",
   "text": "Colour design tokens live in theme.css",
   "kind": "fact",
   "subject": "design-tokens",
   "attribute": "location",
   "value": "theme.css",
   "confidence": 0.6,
   "status": "superseded",
   "seq": 9,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "theme.css",
    "design-tokens"
   ]
  },
  {
   "id": "m_0c63f9b826",
   "task": "t_research",
   "text": "Dark mode should follow the OS setting via prefers-color-scheme, mapped onto the design-tokens",
   "kind": "decision",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.8,
   "status": "active",
   "seq": 10,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "prefers-color-scheme",
    "design-tokens",
    "dark-mode"
   ]
  },
  {
   "id": "m_1fb4843577",
   "task": "t_research",
   "text": "Analytics: oldest browser we must support is Safari 16",
   "kind": "fact",
   "subject": "safari",
   "attribute": "min-version",
   "value": "16",
   "confidence": 0.6,
   "status": "superseded",
   "seq": 11,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "safari",
    "browser-support"
   ]
  },
  {
   "id": "m_5a7dfde1dc",
   "task": "t_research",
   "text": "Research done: build on prefers-color-scheme and the design tokens.",
   "kind": "handoff",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 13,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "prefers-color-scheme"
   ]
  },
  {
   "id": "m_42236b22a6",
   "task": null,
   "text": "Release notes draft: dark mode colours come from theme.css",
   "kind": "doc",
   "subject": "release-notes",
   "attribute": "colour-source",
   "value": "theme.css",
   "confidence": 0.6,
   "status": "superseded",
   "seq": 16,
   "author": "Sprout",
   "redactions": [],
   "entities": [
    "theme.css",
    "release-notes",
    "design-tokens"
   ]
  },
  {
   "id": "m_e422204c71",
   "task": "t_build",
   "text": "Design tokens moved from theme.css to tokens.json in the v3 refactor",
   "kind": "fact",
   "subject": "design-tokens",
   "attribute": "location",
   "value": "tokens.json",
   "confidence": 0.95,
   "status": "active",
   "seq": 24,
   "author": "Pixel",
   "redactions": [],
   "entities": [
    "tokens.json",
    "theme.css",
    "design-tokens"
   ]
  },
  {
   "id": "m_e9fcdf671b",
   "task": "t_build",
   "text": "Dark theme implemented as a [data-theme=dark] layer over tokens.json, toggled by prefers-color-scheme",
   "kind": "change",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 25,
   "author": "Pixel",
   "redactions": [],
   "entities": [
    "tokens.json",
    "prefers-color-scheme",
    "data-theme",
    "dark-mode"
   ]
  },
  {
   "id": "m_7c3bd39d35",
   "task": "t_build",
   "text": "Dark theme built. Tokens are in tokens.json now, not theme.css.",
   "kind": "handoff",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 27,
   "author": "Pixel",
   "redactions": [],
   "entities": [
    "tokens.json",
    "theme.css"
   ]
  },
  {
   "id": "m_bb184049d8",
   "task": "t_test",
   "text": "Test matrix says Safari 15.4 still has 9% of our traffic, so the minimum is Safari 15",
   "kind": "fact",
   "subject": "safari",
   "attribute": "min-version",
   "value": "15",
   "confidence": 1.0,
   "status": "active",
   "seq": 30,
   "author": "Jelly",
   "redactions": [],
   "entities": [
    "safari",
    "browser-support",
    "15.4"
   ]
  },
  {
   "id": "m_432cabf9bc",
   "task": "t_test",
   "text": "All dark-mode screens pass WCAG AA contrast on tokens.json colours",
   "kind": "test",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 31,
   "author": "Jelly",
   "redactions": [],
   "entities": [
    "wcag aa",
    "wcag",
    "tokens.json",
    "dark-mode"
   ]
  },
  {
   "id": "m_33987a10be",
   "task": null,
   "text": "Re-ran analytics for the last 90 days: Safari 15.4 is 9.1% of checkout sessions",
   "kind": "evidence",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.95,
   "status": "active",
   "seq": 34,
   "author": "Mochi",
   "redactions": [],
   "entities": [
    "safari",
    "analytics",
    "9.1",
    "15.4"
   ]
  },
  {
   "id": "m_94a5953bac",
   "task": "t_test",
   "text": "Tests pass on Safari 15+, Chrome, Firefox. Contrast AA.",
   "kind": "handoff",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 38,
   "author": "Jelly",
   "redactions": [],
   "entities": [
    "safari",
    "firefox",
    "contrast aa",
    "chrome"
   ]
  },
  {
   "id": "m_e824031b45",
   "task": "t_docs",
   "text": "Release notes: dark mode follows your OS, colours from tokens.json, supported from Safari 15",
   "kind": "doc",
   "subject": "release-notes",
   "attribute": "colour-source",
   "value": "tokens.json",
   "confidence": 0.9,
   "status": "active",
   "seq": 42,
   "author": "Sprout",
   "redactions": [],
   "entities": [
    "tokens.json",
    "safari",
    "release-notes",
    "dark-mode"
   ]
  },
  {
   "id": "m_6443e04579",
   "task": "t_docs",
   "text": "Release notes written from current beliefs only.",
   "kind": "handoff",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 44,
   "author": "Sprout",
   "redactions": [],
   "entities": []
  },
  {
   "id": "m_02f29e4cff",
   "task": "t_ship",
   "text": "Deploy runbook: use access key [REDACTED:api_key] and page on-call at [REDACTED:email] or [REDACTED:phone]",
   "kind": "runbook",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 47,
   "author": "Nimbus",
   "redactions": [
    "api_key",
    "email",
    "phone"
   ],
   "entities": [
    "production",
    "on-call",
    "deploy"
   ]
  },
  {
   "id": "m_032ebedc56",
   "task": "t_ship",
   "text": "Shipped dark mode to production for 100% of users",
   "kind": "decision",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 1.0,
   "status": "active",
   "seq": 49,
   "author": "Nimbus",
   "redactions": [],
   "entities": [
    "production",
    "dark-mode"
   ]
  },
  {
   "id": "m_dd243549fe",
   "task": "t_ship",
   "text": "Deployed to 3 regions. Live.",
   "kind": "handoff",
   "subject": null,
   "attribute": null,
   "value": null,
   "confidence": 0.9,
   "status": "active",
   "seq": 51,
   "author": "Nimbus",
   "redactions": [],
   "entities": []
  }
 ],
 "entities": [
  {
   "name": "dark-mode"
  },
  {
   "name": "night-shift"
  },
  {
   "name": "design-tokens"
  },
  {
   "name": "theme.css"
  },
  {
   "name": "prefers-color-scheme"
  },
  {
   "name": "browser-support"
  },
  {
   "name": "safari"
  },
  {
   "name": "release-notes"
  },
  {
   "name": "tokens.json"
  },
  {
   "name": "data-theme"
  },
  {
   "name": "15.4"
  },
  {
   "name": "wcag"
  },
  {
   "name": "wcag aa"
  },
  {
   "name": "9.1"
  },
  {
   "name": "analytics"
  },
  {
   "name": "chrome"
  },
  {
   "name": "contrast aa"
  },
  {
   "name": "firefox"
  },
  {
   "name": "deploy"
  },
  {
   "name": "on-call"
  },
  {
   "name": "production"
  }
 ],
 "edges": [
  {
   "source": "Mochi",
   "target": "t_research",
   "type": "CLAIMED",
   "seq": 7,
   "resolved_seq": null
  },
  {
   "source": "Pixel",
   "target": "t_build",
   "type": "CLAIMED",
   "seq": 21,
   "resolved_seq": null
  },
  {
   "source": "Jelly",
   "target": "t_test",
   "type": "CLAIMED",
   "seq": 29,
   "resolved_seq": null
  },
  {
   "source": "Sprout",
   "target": "t_docs",
   "type": "CLAIMED",
   "seq": 39,
   "resolved_seq": null
  },
  {
   "source": "Nimbus",
   "target": "m_bb184049d8",
   "type": "CONFIRMED",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "Nimbus",
   "target": "t_ship",
   "type": "CLAIMED",
   "seq": 46,
   "resolved_seq": null
  },
  {
   "source": "t_build",
   "target": "t_research",
   "type": "DEPENDS_ON",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "t_test",
   "target": "t_build",
   "type": "DEPENDS_ON",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "t_docs",
   "target": "t_test",
   "type": "DEPENDS_ON",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "t_ship",
   "target": "t_docs",
   "type": "DEPENDS_ON",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "t_ship",
   "target": "t_test",
   "type": "DEPENDS_ON",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_7070d767de",
   "target": "t_research",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "production",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "release-notes",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "wcag aa",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "wcag",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "data-theme",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "prefers-color-scheme",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "design-tokens",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "dark-mode",
   "target": "night-shift",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_72e7bbfafe",
   "target": "t_research",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "design-tokens",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "design-tokens",
   "target": "release-notes",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "design-tokens",
   "target": "prefers-color-scheme",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "design-tokens",
   "target": "theme.css",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "theme.css",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_0c63f9b826",
   "target": "t_research",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "prefers-color-scheme",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_1fb4843577",
   "target": "t_research",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "browser-support",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "safari",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_5a7dfde1dc",
   "target": "m_0c63f9b826",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_5a7dfde1dc",
   "target": "m_7070d767de",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_5a7dfde1dc",
   "target": "t_research",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_42236b22a6",
   "target": "m_72e7bbfafe",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "release-notes",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "release-notes",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "release-notes",
   "target": "theme.css",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e422204c71",
   "target": "m_72e7bbfafe",
   "type": "SUPERSEDES",
   "seq": 24,
   "resolved_seq": null
  },
  {
   "source": "m_e422204c71",
   "target": "m_72e7bbfafe",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e422204c71",
   "target": "t_build",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "tokens.json",
   "target": "wcag aa",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "tokens.json",
   "target": "wcag",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e9fcdf671b",
   "target": "m_e422204c71",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e9fcdf671b",
   "target": "m_0c63f9b826",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e9fcdf671b",
   "target": "t_build",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "data-theme",
   "target": "tokens.json",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "data-theme",
   "target": "prefers-color-scheme",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_7c3bd39d35",
   "target": "m_e9fcdf671b",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_7c3bd39d35",
   "target": "t_build",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_bb184049d8",
   "target": "m_1fb4843577",
   "type": "CONTRADICTS",
   "seq": 30,
   "resolved_seq": 35
  },
  {
   "source": "m_bb184049d8",
   "target": "t_test",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_bb184049d8",
   "target": "m_1fb4843577",
   "type": "SUPERSEDES",
   "seq": 35,
   "resolved_seq": null
  },
  {
   "source": "15.4",
   "target": "analytics",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "15.4",
   "target": "9.1",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "15.4",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "15.4",
   "target": "browser-support",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_432cabf9bc",
   "target": "m_e9fcdf671b",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_432cabf9bc",
   "target": "t_test",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "wcag",
   "target": "wcag aa",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_33987a10be",
   "target": "m_bb184049d8",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "9.1",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "9.1",
   "target": "analytics",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "analytics",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_94a5953bac",
   "target": "m_bb184049d8",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_94a5953bac",
   "target": "m_432cabf9bc",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_94a5953bac",
   "target": "t_test",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "chrome",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "chrome",
   "target": "firefox",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "chrome",
   "target": "contrast aa",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "contrast aa",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "contrast aa",
   "target": "firefox",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "firefox",
   "target": "safari",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e824031b45",
   "target": "m_42236b22a6",
   "type": "SUPERSEDES",
   "seq": 42,
   "resolved_seq": null
  },
  {
   "source": "m_e824031b45",
   "target": "m_bb184049d8",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e824031b45",
   "target": "m_e9fcdf671b",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e824031b45",
   "target": "m_7070d767de",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_e824031b45",
   "target": "t_docs",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_6443e04579",
   "target": "m_e824031b45",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_6443e04579",
   "target": "t_docs",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_02f29e4cff",
   "target": "t_ship",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "deploy",
   "target": "production",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "deploy",
   "target": "on-call",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "on-call",
   "target": "production",
   "type": "RELATED_TO",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_032ebedc56",
   "target": "m_e824031b45",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_032ebedc56",
   "target": "m_432cabf9bc",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_032ebedc56",
   "target": "t_ship",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_dd243549fe",
   "target": "m_032ebedc56",
   "type": "DERIVED_FROM",
   "seq": null,
   "resolved_seq": null
  },
  {
   "source": "m_dd243549fe",
   "target": "t_ship",
   "type": "FOR_TASK",
   "seq": null,
   "resolved_seq": null
  }
 ],
 "messages": [
  {
   "id": "msg_9616bd44",
   "agent": "Nimbus",
   "text": "Mission: ship dark mode for the Acme web app. Five tasks, wired with DEPENDS_ON.",
   "seq": 6,
   "mentions": []
  },
  {
   "id": "msg_2466572d",
   "agent": "Mochi",
   "text": "Research is in shared memory. Build on prefers-color-scheme + design tokens.",
   "seq": 14,
   "mentions": [
    "m_0c63f9b826"
   ]
  },
  {
   "id": "msg_a03e9c60",
   "agent": "Sprout",
   "text": "Drafted the release notes from Mochi's research.",
   "seq": 17,
   "mentions": [
    "m_42236b22a6"
   ]
  },
  {
   "id": "msg_307b31fa",
   "agent": "Jelly",
   "text": "Claimed 'Implement the dark theme'.",
   "seq": 19,
   "mentions": []
  },
  {
   "id": "msg_f5542e67",
   "agent": "Pixel",
   "text": "Claim rejected: already claimed by Jelly. Moving on, no duplicate work.",
   "seq": 20,
   "mentions": []
  },
  {
   "id": "msg_ece7bd53",
   "agent": "Jelly",
   "text": "Actually this is Pixel's job. Released the task; Pixel has it now.",
   "seq": 22,
   "mentions": []
  },
  {
   "id": "msg_c00ab99f",
   "agent": "Pixel",
   "text": "Heads up: tokens moved to tokens.json. Old belief superseded.",
   "seq": 28,
   "mentions": [
    "m_e422204c71"
   ]
  },
  {
   "id": "msg_3fad9c71",
   "agent": "Jelly",
   "text": "I disagree with Mochi on minimum Safari. Flagged as a conflict.",
   "seq": 32,
   "mentions": [
    "m_1fb4843577",
    "m_bb184049d8"
   ]
  },
  {
   "id": "msg_daaf0a6f",
   "agent": "Nimbus",
   "text": "Ship check: 1 open conflict(s). Not shipping until resolved.",
   "seq": 33,
   "mentions": []
  },
  {
   "id": "msg_ee4f808a",
   "agent": "Mochi",
   "text": "Jelly was right: minimum is Safari 15. Resolved, with evidence attached.",
   "seq": 36,
   "mentions": [
    "m_33987a10be"
   ]
  },
  {
   "id": "msg_69f0a65d",
   "agent": "Sprout",
   "text": "My draft was flagged for review: it rested on theme.css. Rewrote the notes from tokens.json.",
   "seq": 45,
   "mentions": [
    "m_e824031b45"
   ]
  },
  {
   "id": "msg_c32f9844",
   "agent": "Nimbus",
   "text": "Tried to save the deploy credentials. AgentOS redacted them before they reached shared memory.",
   "seq": 48,
   "mentions": [
    "m_02f29e4cff"
   ]
  },
  {
   "id": "msg_0642c17b",
   "agent": "Nimbus",
   "text": "Fixed, tested and shipped. Ask me why and I'll show you the graph.",
   "seq": 52,
   "mentions": [
    "m_032ebedc56"
   ]
  }
 ],
 "reads": [
  {
   "agent": "Mochi",
   "memory": "m_33987a10be",
   "seq": 34,
   "first_seq": 34
  },
  {
   "agent": "Mochi",
   "memory": "m_5a7dfde1dc",
   "seq": 13,
   "first_seq": 13
  },
  {
   "agent": "Mochi",
   "memory": "m_1fb4843577",
   "seq": 11,
   "first_seq": 11
  },
  {
   "agent": "Mochi",
   "memory": "m_0c63f9b826",
   "seq": 10,
   "first_seq": 10
  },
  {
   "agent": "Mochi",
   "memory": "m_72e7bbfafe",
   "seq": 9,
   "first_seq": 9
  },
  {
   "agent": "Mochi",
   "memory": "m_7070d767de",
   "seq": 8,
   "first_seq": 8
  },
  {
   "agent": "Pixel",
   "memory": "m_7c3bd39d35",
   "seq": 27,
   "first_seq": 27
  },
  {
   "agent": "Pixel",
   "memory": "m_e9fcdf671b",
   "seq": 25,
   "first_seq": 25
  },
  {
   "agent": "Pixel",
   "memory": "m_e422204c71",
   "seq": 24,
   "first_seq": 24
  },
  {
   "agent": "Pixel",
   "memory": "m_7070d767de",
   "seq": 23,
   "first_seq": 23
  },
  {
   "agent": "Pixel",
   "memory": "m_5a7dfde1dc",
   "seq": 23,
   "first_seq": 23
  },
  {
   "agent": "Pixel",
   "memory": "m_72e7bbfafe",
   "seq": 23,
   "first_seq": 23
  },
  {
   "agent": "Pixel",
   "memory": "m_42236b22a6",
   "seq": 23,
   "first_seq": 23
  },
  {
   "agent": "Pixel",
   "memory": "m_0c63f9b826",
   "seq": 23,
   "first_seq": 23
  },
  {
   "agent": "Jelly",
   "memory": "m_94a5953bac",
   "seq": 38,
   "first_seq": 38
  },
  {
   "agent": "Jelly",
   "memory": "m_432cabf9bc",
   "seq": 31,
   "first_seq": 31
  },
  {
   "agent": "Jelly",
   "memory": "m_bb184049d8",
   "seq": 30,
   "first_seq": 30
  },
  {
   "agent": "Sprout",
   "memory": "m_6443e04579",
   "seq": 44,
   "first_seq": 44
  },
  {
   "agent": "Sprout",
   "memory": "m_e824031b45",
   "seq": 42,
   "first_seq": 42
  },
  {
   "agent": "Sprout",
   "memory": "m_bb184049d8",
   "seq": 41,
   "first_seq": 41
  },
  {
   "agent": "Sprout",
   "memory": "m_e422204c71",
   "seq": 40,
   "first_seq": 40
  },
  {
   "agent": "Sprout",
   "memory": "m_42236b22a6",
   "seq": 16,
   "first_seq": 16
  },
  {
   "agent": "Sprout",
   "memory": "m_7070d767de",
   "seq": 15,
   "first_seq": 15
  },
  {
   "agent": "Sprout",
   "memory": "m_1fb4843577",
   "seq": 15,
   "first_seq": 15
  },
  {
   "agent": "Sprout",
   "memory": "m_0c63f9b826",
   "seq": 15,
   "first_seq": 15
  },
  {
   "agent": "Sprout",
   "memory": "m_5a7dfde1dc",
   "seq": 15,
   "first_seq": 15
  },
  {
   "agent": "Sprout",
   "memory": "m_72e7bbfafe",
   "seq": 15,
   "first_seq": 15
  },
  {
   "agent": "Nimbus",
   "memory": "m_dd243549fe",
   "seq": 51,
   "first_seq": 51
  },
  {
   "agent": "Nimbus",
   "memory": "m_032ebedc56",
   "seq": 49,
   "first_seq": 49
  },
  {
   "agent": "Nimbus",
   "memory": "m_02f29e4cff",
   "seq": 47,
   "first_seq": 47
  }
 ],
 "tasks": [
  {
   "id": "t_research",
   "title": "Research dark mode for the Acme web app",
   "status": "done",
   "owner": "Mochi",
   "depends_on": [],
   "seq": 1,
   "claimed_seq": 7,
   "done_seq": 12
  },
  {
   "id": "t_build",
   "title": "Implement the dark theme",
   "status": "done",
   "owner": "Pixel",
   "depends_on": [
    "t_research"
   ],
   "seq": 2,
   "claimed_seq": 21,
   "done_seq": 26
  },
  {
   "id": "t_test",
   "title": "Test dark mode across browsers",
   "status": "done",
   "owner": "Jelly",
   "depends_on": [
    "t_build"
   ],
   "seq": 3,
   "claimed_seq": 29,
   "done_seq": 37
  },
  {
   "id": "t_docs",
   "title": "Write release notes",
   "status": "done",
   "owner": "Sprout",
   "depends_on": [
    "t_test"
   ],
   "seq": 4,
   "claimed_seq": 39,
   "done_seq": 43
  },
  {
   "id": "t_ship",
   "title": "Ship to production",
   "status": "done",
   "owner": "Nimbus",
   "depends_on": [
    "t_docs",
    "t_test"
   ],
   "seq": 5,
   "claimed_seq": 46,
   "done_seq": 50
  }
 ],
 "conflicts": [],
 "inboxes": {
  "Jelly": [],
  "Mochi": [
   {
    "stale_id": "m_72e7bbfafe",
    "you_believed": "Colour design tokens live in theme.css",
    "current_id": "m_e422204c71",
    "now_true": "Design tokens moved from theme.css to tokens.json in the v3 refactor",
    "updated_by": "Pixel",
    "confidence": 0.95
   },
   {
    "stale_id": "m_1fb4843577",
    "you_believed": "Analytics: oldest browser we must support is Safari 16",
    "current_id": "m_bb184049d8",
    "now_true": "Test matrix says Safari 15.4 still has 9% of our traffic, so the minimum is Safari 15",
    "updated_by": "Jelly",
    "confidence": 1.0
   }
  ],
  "Nimbus": [],
  "Pixel": [
   {
    "stale_id": "m_42236b22a6",
    "you_believed": "Release notes draft: dark mode colours come from theme.css",
    "current_id": "m_e824031b45",
    "now_true": "Release notes: dark mode follows your OS, colours from tokens.json, supported from Safari 15",
    "updated_by": "Sprout",
    "confidence": 0.9
   }
  ],
  "Sprout": []
 },
 "needs_review": [],
 "now": 52,
 "stats": {
  "agents": 5,
  "memories": 18,
  "active": 15,
  "superseded": 3,
  "entities": 21,
  "open_conflicts": 0,
  "stale_alerts": 3,
  "redactions": 3,
  "needs_review": 0
 },
 "store": "data/agentos.rl"
};
