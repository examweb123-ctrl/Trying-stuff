# Auto Scaling Web App — Setup Log (Phase 1: IAM + Networking)

Profile used: `autoscaling-project`
Region: `us-east-1`
NAT Gateway: **skipped** (cost saving — private subnets have no outbound internet path)

---

## 0. Session setup

Run this at the start of every new PowerShell window before anything else:

```powershell
$env:AWS_PROFILE = "autoscaling-project"
```

If you need to restore variables from a previous session:

```powershell
. .\flask-asg-project\scripts\env.ps1
```

Check a restored variable:

```powershell
echo $env:VPC_ID
```

---

## 1. IAM credentials (one-time setup)

```powershell
aws configure --profile autoscaling-project
```

Verify:

```powershell
aws sts get-caller-identity --profile autoscaling-project
```

---

## 2. Create the VPC

```powershell
$VPC_ID = aws ec2 create-vpc --cidr-block 10.0.0.0/16 --query "Vpc.VpcId" --output text
echo $VPC_ID

aws ec2 modify-vpc-attribute --vpc-id $VPC_ID --enable-dns-support "Value=true"
aws ec2 modify-vpc-attribute --vpc-id $VPC_ID --enable-dns-hostnames "Value=true"

aws ec2 create-tags --resources $VPC_ID --tags "Key=Name,Value=flask-asg-vpc"
```

Save it:

```powershell
"`$env:VPC_ID = `"$VPC_ID`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

**Verify:** VPC console → state should show `available`.

---

## 3. Create subnets (2 public, 2 private)

```powershell
$SUB_PUB1 = aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.1.0/24 --availability-zone us-east-1a --query "Subnet.SubnetId" --output text
$SUB_PUB2 = aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.3.0/24 --availability-zone us-east-1b --query "Subnet.SubnetId" --output text
$SUB_PRI1 = aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.2.0/24 --availability-zone us-east-1a --query "Subnet.SubnetId" --output text
$SUB_PRI2 = aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.4.0/24 --availability-zone us-east-1b --query "Subnet.SubnetId" --output text

aws ec2 create-tags --resources $SUB_PUB1 --tags "Key=Name,Value=public-1a"
aws ec2 create-tags --resources $SUB_PUB2 --tags "Key=Name,Value=public-1b"
aws ec2 create-tags --resources $SUB_PRI1 --tags "Key=Name,Value=private-1a"
aws ec2 create-tags --resources $SUB_PRI2 --tags "Key=Name,Value=private-1b"
```

Save all four:

```powershell
"`$env:SUB_PUB1 = `"$SUB_PUB1`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:SUB_PUB2 = `"$SUB_PUB2`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:SUB_PRI1 = `"$SUB_PRI1`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:SUB_PRI2 = `"$SUB_PRI2`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

**Verify:** VPC console → Subnets → 4 subnets with correct CIDRs and AZs.

---

## 4. Internet Gateway + public route table

```powershell
$IGW_ID = aws ec2 create-internet-gateway --query "InternetGateway.InternetGatewayId" --output text
aws ec2 attach-internet-gateway --vpc-id $VPC_ID --internet-gateway-id $IGW_ID
aws ec2 create-tags --resources $IGW_ID --tags "Key=Name,Value=flask-asg-igw"

$PUB_RT = aws ec2 create-route-table --vpc-id $VPC_ID --query "RouteTable.RouteTableId" --output text
aws ec2 create-route --route-table-id $PUB_RT --destination-cidr-block 0.0.0.0/0 --gateway-id $IGW_ID
aws ec2 associate-route-table --subnet-id $SUB_PUB1 --route-table-id $PUB_RT
aws ec2 associate-route-table --subnet-id $SUB_PUB2 --route-table-id $PUB_RT
aws ec2 create-tags --resources $PUB_RT --tags "Key=Name,Value=public-rt"
```

Save:

```powershell
"`$env:IGW_ID = `"$IGW_ID`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:PUB_RT = `"$PUB_RT`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

**⚠️ Known failure mode:** new subnets are auto-attached to the VPC's *default* route table when created. If `associate-route-table` errors with `Resource.AlreadyAssociated`, the subnet is still on the default table. Fix by replacing the association instead of creating a new one:

```powershell
$OLD_ASSOC = aws ec2 describe-route-tables --filters "Name=association.subnet-id,Values=$SUB_PUB1" --query "RouteTables[0].Associations[?SubnetId=='$SUB_PUB1'].RouteTableAssociationId" --output text
aws ec2 replace-route-table-association --association-id $OLD_ASSOC --route-table-id $PUB_RT
```

Repeat for `$SUB_PUB2`.

**Verify:**

```powershell
aws ec2 describe-route-tables --route-table-ids $PUB_RT --query "RouteTables[0].{Routes:Routes[*].DestinationCidrBlock,Subnets:Associations[*].SubnetId}" --output table
```

Should show `0.0.0.0/0` and `10.0.0.0/16` as routes, both public subnets under Subnets.

---

## 5. Private route table (no NAT — isolated, local traffic only)

```powershell
$PRI_RT = aws ec2 create-route-table --vpc-id $VPC_ID --query "RouteTable.RouteTableId" --output text
aws ec2 associate-route-table --subnet-id $SUB_PRI1 --route-table-id $PRI_RT
aws ec2 associate-route-table --subnet-id $SUB_PRI2 --route-table-id $PRI_RT
aws ec2 create-tags --resources $PRI_RT --tags "Key=Name,Value=private-rt"
```

Save:

```powershell
"`$env:PRI_RT = `"$PRI_RT`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

**Verify:**

```powershell
aws ec2 describe-route-tables --route-table-ids $PRI_RT --query "RouteTables[0].{Routes:Routes[*].DestinationCidrBlock,Subnets:Associations[*].SubnetId}" --output table
```

Should show only `10.0.0.0/16` (local), no `0.0.0.0/0` route, both private subnets listed.

---

## Decision log

- **NAT Gateway: skipped.** Saves ~$32–40/month. Consequence: private-subnet EC2 instances have **no outbound internet path** — no `yum update`, no `pip install` at boot. The bootstrap script must be adjusted later (bake dependencies into the AMI ahead of time, and/or use SSM/S3 VPC endpoints for AWS-service traffic instead of the public internet). Flag this again before writing the launch template.

## Current state (end of Phase 1)

| Resource | ID variable | Purpose |
|---|---|---|
| VPC | `$VPC_ID` | 10.0.0.0/16 |
| Public subnet 1a | `$SUB_PUB1` | ALB |
| Public subnet 1b | `$SUB_PUB2` | ALB |
| Private subnet 1a | `$SUB_PRI1` | EC2 instances |
| Private subnet 1b | `$SUB_PRI2` | EC2 instances |
| Internet Gateway | `$IGW_ID` | Public internet access |
| Public route table | `$PUB_RT` | Routes public subnets to IGW |
| Private route table | `$PRI_RT` | Local-only, no NAT |

**Next phase:** Security groups (ALB-sg, EC2-sg).
