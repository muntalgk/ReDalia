# Security

Please report vulnerabilities privately, from the
[Security tab](https://github.com/muntalgk/redalia/security/advisories/new) of the repository.
Do not include API keys or addon links in a report or in a public issue.

## What to know

- The addon link contains the user's API key encrypted with the instance's `SECRET_KEY`. Whoever has
  the link cannot read the key, but can use the account through the addon.
- Whoever runs an instance holds `SECRET_KEY` and sees requests as they arrive, so they could read
  the keys. People who do not trust the operator of an instance should host their own.
- The instance writes no key, link or viewer address to disk or to its logs. A reverse proxy in front
  of it may log full addresses, links included: turn that off, as described in the README.
- When no file of a torrent fits, the log gets the torrent and the episode, never who asked.
- A P2P link contains no key. Whoever watches through it shows their address to the other people on
  the same torrent.
- An instance asks GitHub once a day if a new release is out. The request carries nothing about
  users, and `UPDATE_CHECK=false` turns it off.
- To revoke a debrid link, reset the API key on the debrid service.
