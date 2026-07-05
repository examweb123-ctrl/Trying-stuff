# Auto Scaling Web App — Setup Log (Phase 2: Security Groups)

Profile used: `autoscaling-project`
Region: `us-east-1`
Depends on: Phase 1 (VPC, subnets) — `$VPC_ID` must be set.

---

## 0. Restore session variables if needed

```powershell
$env:AWS_PROFILE = "autoscaling-project"
. .\flask-asg-project\scripts\env.ps1
$VPC_ID = $env:VPC_ID
```

---

## 1. ALB security group — allow HTTP/HTTPS from the internet

```powershell
$ALB_SG = aws ec2 create-security-group --group-name alb-sg --description "Allow HTTP/HTTPS from internet" --vpc-id $VPC_ID --query "GroupId" --output text
aws ec2 authorize-security-group-ingress --group-id $ALB_SG --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $ALB_SG --protocol tcp --port 443 --cidr 0.0.0.0/0
aws ec2 create-tags --resources $ALB_SG --tags "Key=Name,Value=alb-sg"
```

---

## 2. EC2 security group — allow traffic only from the ALB, port 5000

```powershell
$EC2_SG = aws ec2 create-security-group --group-name ec2-sg --description "Allow traffic from ALB only" --vpc-id $VPC_ID --query "GroupId" --output text
aws ec2 authorize-security-group-ingress --group-id $EC2_SG --protocol tcp --port 5000 --source-group $ALB_SG
aws ec2 create-tags --resources $EC2_SG --tags "Key=Name,Value=ec2-sg"
```

**Key detail:** `--source-group $ALB_SG` instead of a CIDR block. This means "only allow traffic coming from something wearing the ALB's security group," not any particular IP range. Combined with the private subnets having no route to the internet (NAT skipped), EC2 instances are locked down to exactly one trusted entry point — the ALB.

**Note:** No `nat-sg` created — NAT Gateway was skipped in Phase 1, so this group from the original plan doesn't apply.

---

## 3. Verify

```powershell
aws ec2 describe-security-groups --group-ids $ALB_SG --query "SecurityGroups[0].IpPermissions" --output table
aws ec2 describe-security-groups --group-ids $EC2_SG --query "SecurityGroups[0].IpPermissions" --output table
```

Expected: `alb-sg` shows ports 80 and 443 open from `0.0.0.0/0`. `ec2-sg` shows port 5000 open, with the source listed as the ALB security group ID (not a CIDR).

---

## 4. Save to env.ps1

```powershell
"`$env:ALB_SG = `"$ALB_SG`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:EC2_SG = `"$EC2_SG`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

---

## Current state (end of Phase 2)

| Resource | ID variable | Purpose |
|---|---|---|
| ALB security group | `$ALB_SG` | Accepts 80/443 from internet |
| EC2 security group | `$EC2_SG` | Accepts 5000 from ALB-sg only |

**Next phase:** Launch a single EC2 instance manually (not via ASG yet) to test the bootstrap script and confirm the Flask app runs correctly before building the Launch Template and Auto Scaling Group.
