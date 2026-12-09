# Contributing

Thanks for helping keep the Summer 2027 internship list useful and current.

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
- Do not add credentials, tokens, personal information, email addresses, or private job-board data.
- Do not copy an existing listing. Keep one canonical entry per posting URL.
- Mark a role closed by opening an issue with the posting URL rather than deleting history in a pull request.
- Keep changes focused. Do not reformat the entire generated data file for a one-role correction.

## Generated data

`data/internships.json` and the README tables are generated publication artifacts. Maintainers may regenerate them from Flow after review. Contributions that change the source data should include enough information for the maintainer to reproduce the change.

## Pull requests

Every pull request must:

- pass the `validate` GitHub Actions check;
- contain only public, job-related information;
- link to the official employer posting for every new or corrected role; and
- state whether the role was checked recently.

Please do not include secrets in issues or pull requests. See [SECURITY.md](SECURITY.md) for private security reports.
