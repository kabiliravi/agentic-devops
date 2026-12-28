# Linux host diagnostics

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)

![Linux host diagnostics workflow](assets/workflow.png)

[Editable draw.io source](assets/workflow.drawio) | [Skill instructions](SKILL.md)

## SSH access without deployment

![Account and key workflow](assets/ssh-access.png) | [Editable diagram](assets/ssh-access.drawio)

1. Start the skill on your trusted workstation. At the first target selector choose **E**. Enter the destination hostname or IPv4, account, port and credential label such as `staging_deploy`.
2. Choose **G** to generate a dedicated pair or **I** for an existing key. Compare the server host fingerprint with the server console before accepting. Use your existing SSH login to install the public key. Review the account and fingerprint before AUTHORIZE.
3. Approve TEST for a noninteractive sign-in with that key. On retry choose **I** and keep the same path. Check home directory permissions and SSH policy if access fails.
4. In Jenkins diagnostics select **E**, then **W** and **I** with the same path. Store the private key as a Secret file. Choose **N** to test SSH and SCP from a trusted agent.

The trusted workstation retains the unencrypted private key outside Git. Limit access to its owner. Only the public key belongs in the destination account's `~/.ssh/authorized_keys`. The server host key identifies the server separately. Any SSH account with shell access and a writable home can enroll itself if server policy allows public keys. A different operator needs sudo permission as the target account. To revoke access, remove the matching public key line and retire the Jenkins credential after checking dependent jobs.

## Walk through the task

1. Confirm target machine.
2. Inspect disk use.
3. Review memory headroom.
4. Select a systemd unit.
5. Read unit state.
6. Investigate failures before restart.

Use timestamps and service logs to separate a resource constraint from a process failure.

## Practice with the assistant

Run the launcher from this directory. Use Git Bash on Windows or a Unix shell.

```bash
sh start.sh
```

Press **@**, choose a provider, then use **R** for an answer grounded in the skill guides. Ask this question and check the cited section before acting.

> For linux-server-admin, what evidence should I gather before I proceed from "Review memory headroom" to "Select a systemd unit"? How can I verify the result of "Investigate failures before restart"?

Use **H** to diagnose a sanitized error or **C** to propose a change. Review the entire preview before **SEND**. Compare the recommendation to the source code and stop if the target, authority or evidence is unclear.

## Guided operations and AI

Highlight **linux-server-admin** in the parent launcher and press **!**. Use **O** to
open the tool. After verifying a step, **D** marks it reviewed and advances. **P** goes back,
**N** revisits an unlocked step, **Z** shows logs and **X** closes the walkthrough.
The checklist is local and does not execute the step automatically.

- **LangChain** runs in [skill_ai.py](scripts/skill_ai.py) after you approve **SEND**.
  At step 3, ?Review memory headroom.?, try **A ? provider ? H** and ask what evidence would
  justify continuing. **C** includes a selected file for a proposed change. **DRAFT**
  saves the suggestion for review outside Git.
- **LangGraph** is optional. Choose **@ ? provider ? R**, ask how to verify
  ?Investigate failures before restart.?, then choose **L** at the retrieval prompt. The graph in
  [enterprise_ai.py](scripts/enterprise_ai.py) runs `retrieve ? rank_and_bound ? ground`.
  Enter uses the same steps without LangGraph. Check the cited guide before acting.

## Menu help

Highlight a row and press **?** to read its guide. Scroll with arrows or Page Up/Down,
search with **/** and return with **Q** or Esc. For [provider keys and menu controls](../../common/README.md),
open **@**, highlight a provider and press **?** before signing in.

---

[GPL v3 only](../../../../LICENSE) · [**Donate Now**](https://www.paypal.com/donate/?business=kabiliravi%40gmail.com)
