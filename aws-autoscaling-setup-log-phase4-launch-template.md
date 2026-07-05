# Auto Scaling Web App — Setup Log (Report Phase 4: Launch Template and AMI)

Profile used: `autoscaling-project`
Region: `us-east-1`
Depends on: golden AMI (`$NEW_AMI_ID`) from the manual-test phase, `$EC2_SG` from Phase 2.

**Key difference from the report:** no `UserData` bootstrap script needed in the launch template.
The golden AMI already has Flask, gunicorn, and the systemd service pre-installed and enabled, so
new instances boot straight into a running app with zero setup — which also matters since private
subnets have no NAT/internet access to run `yum`/`pip` at boot.

---

## 0. Restore session variables if needed

```powershell
$env:AWS_PROFILE = "autoscaling-project"
. .\flask-asg-project\scripts\env.ps1
```

---

## 1. IAM role + instance profile for EC2 instances

**Prerequisite fix:** the `project` IAM user initially lacked `iam:CreateRole` permission. Fixed by
attaching `IAMFullAccess` via the console (CLI self-attachment was blocked — a user generally can't
grant itself new permissions).

Trust policy (must be written **without a UTF-8 BOM**, or `create-role` fails with
`MalformedPolicyDocument` — use `[System.IO.File]::WriteAllText(...)`, not `Out-File -Encoding utf8`,
which adds a BOM):

```powershell
$json = @'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "ec2.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
'@
[System.IO.File]::WriteAllText("$PWD\flask-asg-project\infra\trust-policy.json", $json)
```

Create the role:

```powershell
aws iam create-role --role-name flask-ec2-role --assume-role-policy-document file://flask-asg-project/infra/trust-policy.json
```

Attach policies — CloudWatch (for scaling metrics) and SSM (for Session Manager access instead of
SSH):

```powershell
aws iam attach-role-policy --role-name flask-ec2-role --policy-arn arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy
aws iam attach-role-policy --role-name flask-ec2-role --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
```

Create the instance profile and attach the role:

```powershell
aws iam create-instance-profile --instance-profile-name flask-ec2-profile
aws iam add-role-to-instance-profile --instance-profile-name flask-ec2-profile --role-name flask-ec2-role
```

Wait ~15 seconds for IAM propagation before referencing the profile in a launch template.

---

## 2. Launch Template

**Key gotcha:** passing JSON inline via `--launch-template-data "{...}"` breaks in PowerShell — its
quote-escaping (`\"`) is not handled the way bash does it, and the AWS CLI receives a mangled
string. Fix: write the launch template data to a file (double-quoted heredoc `@"..."@` so PowerShell
variable substitution works), then reference it with `file://`.

```powershell
$ltJson = @"
{
  "ImageId": "$NEW_AMI_ID",
  "InstanceType": "t3.micro",
  "SecurityGroupIds": ["$EC2_SG"],
  "IamInstanceProfile": { "Name": "flask-ec2-profile" }
}
"@
[System.IO.File]::WriteAllText("$PWD\flask-asg-project\infra\launch-template-data.json", $ltJson)
```

Verify the file has real values substituted in (not literal `$VAR` text) before using it:

```powershell
Get-Content flask-asg-project\infra\launch-template-data.json
```

Create the launch template:

```powershell
$LT_ID = aws ec2 create-launch-template --launch-template-name flask-asg-lt --version-description "v1 - golden AMI with Flask+gunicorn baked in" --launch-template-data file://flask-asg-project/infra/launch-template-data.json --query "LaunchTemplate.LaunchTemplateId" --output text
```

Result: `lt-001011ecdadaefbe6`

---

## 3. Verify

```powershell
aws ec2 describe-launch-templates --launch-template-ids $LT_ID --query "LaunchTemplates[0].{Name:LaunchTemplateName,Version:LatestVersionNumber}" --output table

aws iam get-instance-profile --instance-profile-name flask-ec2-profile --query "InstanceProfile.Roles[0].RoleName" --output text
```

Expected: template name `flask-asg-lt`, version `1`; instance profile role → `flask-ec2-role`.

---

## Save to env.ps1

```powershell
"`$LT_ID = `"$LT_ID`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

---

## Current state (end of Report Phase 4)

| Resource | ID variable | Notes |
|---|---|---|
| IAM role | `flask-ec2-role` | CloudWatch metrics + SSM Session Manager access |
| Instance profile | `flask-ec2-profile` | Attached to the role above |
| Launch Template | `$LT_ID` | References golden AMI, `$EC2_SG`, no user-data needed |

**Lessons carried forward:**
- Always write JSON files with `[System.IO.File]::WriteAllText(...)` in PowerShell, not
  `Out-File -Encoding utf8` (BOM breaks AWS CLI JSON parsing).
- Never pass JSON inline as a `--...-data "{...}"` string argument in PowerShell — write to a file
  and use `file://` instead.
- IAM permission changes (create-role, attach-policy) can take ~15s to propagate before referencing
  them in other resources.

**Next phase (Report Phase 5 — Auto Scaling Group):** create the ASG using `$LT_ID`, targeting
`$SUB_PRI1`/`$SUB_PRI2`, registered with `$TG_ARN`, min 2 / desired 2 / max 6.
