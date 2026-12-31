---
name: maintenance-schedule
description: Keeps a page that lists the tokens, keys and certificates which expire or need rotation, with how to renew each one.
when_to_use: Asked what is due or what expires soon, or a change adds, renews or removes a token, a key, a certificate or a password that somebody has to renew.
---

# Keeping the maintenance schedule

**Form:** reference

## Applies to

Use this skill in two cases:

- The user asks what is due, what expires soon, or when something was last renewed.
- A change adds, renews or removes a credential that expires, that has to be rotated, or that
  stops working without a clear error. A credential is a token, a key, a certificate or a
  password. Update the page in the same change.

The page never contains the value of a credential.

## Why this exists

A token that expires causes a failure that points somewhere else: a workflow that opens no
pull request, or a service that cannot be reached, with no change in the repository that
explains it. One page with every date lets somebody renew a token before that happens.

## Before you start

`<repo>` is the checkout that you are working in. Read whichever of these files exists, and
follow it where it differs from this one. `<top>` is what `git -C <repo> rev-parse
--show-toplevel` prints:

- `<top>/.helen/skills/extensions/maintenance-schedule.md`
- `<top>/.agents/.helen/skills/extensions/maintenance-schedule.md`

The extension names the page, and the commands that check a credential in this repository.
Without an extension, look for the page:

```sh
git -C <repo> grep -il -e "last checked" -e "rotat" -e "expire" -- '*.md'
```

If there is none, propose one to the user, with "What an entry says" as its form.

Never print the value of a credential, not even to find out whether it changed. The name is
enough to see that it exists.

## What an entry says

| Part | Content |
| --- | --- |
| name | the name of the secret or the key, as it is stored |
| what it is for | what stops working without it, and what that failure looks like |
| what it may do | the permissions, and the repositories or machines |
| expiry | the date, or how long it is valid, or "does not expire, rotate every year" |
| how to renew it | the steps, or a link to them, with who can do them |
| last checked | the date, and what was looked at |

Write the dates as `Expiry: 2026-01-05` and `Last checked: 2026-01-05`, with no words between
the label and the date. Then the script of skill `repo-status` can say when one is due.

Do not list a credential that never expires, needs no rotation, and fails with a clear error.

If other people can read the repository, leave out what protects a service, which services can
be reached from outside, and which credential is weak or was never changed. Tell the user
those, and ask where such notes belong.

## Review the page

1. Read the whole page.
2. Check each entry where the credential lives, such as the settings page of the service or a
   command that lists names and dates. Do not decide from the repository whether a credential
   is valid, because it can be revoked or renewed without a commit.
3. If you cannot check an entry, say so in it, and tell the user what to look at. Do not change
   its date.
4. Set "last checked" to today for each entry that you checked, also when nothing changed.
5. If something is due, tell the user, with the steps to renew it. Renew it yourself only if
   they ask.

## Add or change an entry

1. Write the entry in the same change that adds or renews the credential.
2. Take the expiry from the service. GitHub, for example, shows it in the list of tokens. If you
   do not know the date, write "unknown", and ask the user.
3. If the change removes a credential, remove its entry, and tell the user to revoke the
   credential in the service too.

## Default passwords

A service that still has the password of its manufacturer has a working account, and the
password is public. Do not describe it as "not set up yet", because a reader takes that to mean
that there is no account. Say that the account works, that the password is public, and what the
account may do. In a repository that other people can read, tell this only to the user.

A password that was set once and never changed is a different case. Say that it was never
rotated.

## If something fails

- **The page and the service disagree.** The service is right. Correct the entry.
- **A credential was printed.** Tell the user at once, so that they can revoke it. Then follow
  the rules of the repository for a leaked secret.

_Version: 1_
_Last modified: 2026-12-27_
