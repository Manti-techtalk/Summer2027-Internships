# Internship data contract

This repository keeps the contributor experience simple while publishing richer machine-readable data.

## Contributor input

A contributor only needs to provide one thing: the employer's official public job URL. Company, title, location, season, deadline, and notes are optional hints. Contributors should not need to identify the ATS or fill in fields they cannot verify.

Use the [new internship issue form](https://github.com/Manti-techtalk/Summer2027-Internships/issues/new?template=new-internship.yml) for URL-only submissions.

## Published record

`data/internships.json` is the canonical public snapshot. `data/internships.csv`, `data/internships.rss`, and the README are generated outputs and should not be edited by hand.

The scheduled updater reads Flow's cached public export at `https://api.autonlabs.co/jobs/public/internships/`. That endpoint performs the database-side active internship and supported-ATS selection before the repository applies its final freshness, canonical-URL, and deduplication checks.

The existing required fields remain stable for compatibility:

- `company`
- `title`
- `location`
- `field`
- `url`
- `flow_supported`
- `posted`

Enrichment fields may be added when verified:

| Field | Meaning |
| --- | --- |
| `role_category` | Normalized category such as `software_engineering` or `data_science`. |
| `ats` | Detected application platform, or `unknown`. |
| `remote_status` | `onsite`, `hybrid`, `remote`, or `unknown`. |
| `posted_at` | Original posting date or timestamp when available. |
| `last_verified_at` | Last time the public posting was checked. |
| `application_deadline` | Deadline when explicitly stated, otherwise `null`. |
| `internship_type` | `summer`, `fall`, `spring`, `co_op`, `new_grad`, `year_round`, or `unknown`. |
| `company_type` | `startup`, `small_business`, `nonprofit`, `public_company`, `government`, `university`, or `unknown`. |

Unknown values should be represented explicitly as `unknown` or `null`, not guessed. The original public URL is always the source of truth.
