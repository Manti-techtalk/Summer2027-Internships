# Contributing

Thanks for helping keep the Summer 2027 internship list useful and current.

## Submit a role without writing code

You do not need to edit JSON, know an ATS, or open a pull request to share a role. Use the [new internship form](https://github.com/Manti-techtalk/Summer2027-Internships/issues/new?template=new-internship.yml) and paste the employer's official public job URL. Company, title, location, season, and deadline are helpful but optional.

The maintainer or enrichment process will verify the posting, detect its ATS, and fill in the published metadata. Please do not guess fields or include private application links.

## Contribution flow

1. Fork this repository on GitHub.
2. Clone your fork and add the upstream repository:

   ```bash
   git clone https://github.com/YOUR_USERNAME/Summer2027-Internships.git
   cd Summer2027-Internships
   git remote add upstream https://github.com/Manti-techtalk/Summer2027-Internships.git
   ```

3. Create a focused branch from `main`:

   ```bash
   git checkout -b add-company-name
   ```

4. Make the change, then run the local validation command:

   ```bash
   python scripts/validate_internships.py
   ```

5. Push the branch to your fork and open a pull request against `main`.
6. Explain the source and why the listing is still open. A maintainer will review it before merge.

Do not push directly to `main`. Direct pushes are disabled for the canonical repository.

## Data requirements

- Use the employer's public job posting as the source of truth.
- Include the direct application URL, not a tracking link or a private URL.
- A URL-only issue submission is a valid contribution; enrichment happens before publication.
- Do not add credentials, tokens, personal information, email addresses, or private job-board data.
- Do not copy an existing listing. Keep one canonical entry per posting URL.
- Mark a role closed by opening an issue with the posting URL rather than deleting history in a pull request.
- Keep changes focused. Do not reformat the entire generated data file for a one-role correction.

## Generated data

`data/internships.json` and the README tables are generated publication artifacts. Maintainers may regenerate them from Flow after review. The [data contract](data/README.md) describes the small contributor input and the richer published record. Contributions that change the source data should include enough information for the maintainer to reproduce the change.

## Pull requests

Every pull request must:

- pass the `validate` GitHub Actions check;
- contain only public, job-related information;
- link to the official employer posting for every new or corrected role; and
- state whether the role was checked recently.

Please do not include secrets in issues or pull requests. See [SECURITY.md](SECURITY.md) for private security reports.
