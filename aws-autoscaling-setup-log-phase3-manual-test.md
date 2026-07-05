# Auto Scaling Web App — Setup Log (Phase 3: Manual Instance Test + Golden AMI)

Profile used: `autoscaling-project`
Region: `us-east-1`
Depends on: Phase 1 (VPC/subnets), Phase 2 (security groups).

**Note:** This phase is not one of the report's original six phases — it's an inserted step between
the report's Phase 2 (Security Groups) and Phase 4 (Launch Template and AMI). Purpose: verify the
Flask app and bootstrap steps work on a real instance *before* baking them into an AMI and
automating with a Launch Template + Auto Scaling Group. Debugging one instance by hand is much
easier than debugging a whole fleet.

---

## 0. Restore session variables if needed

```powershell
$env:AWS_PROFILE = "autoscaling-project"
. .\flask-asg-project\scripts\env.ps1
```

---

## 1. Find the base Amazon Linux 2023 AMI

```powershell
$AMI_ID = aws ec2 describe-images --owners amazon --filters "Name=name,Values=al2023-ami-2023.*-x86_64" "Name=state,Values=available" --query "sort_by(Images, &CreationDate)[-1].ImageId" --output text
```

## 2. Create a key pair (for manual SSH testing only)

```powershell
aws ec2 create-key-pair --key-name flask-asg-key --query "KeyMaterial" --output text | Out-File -Encoding ascii flask-asg-project\flask-asg-key.pem
```

## 3. Launch test instance into a PUBLIC subnet (temporary — for internet access to install packages)

```powershell
aws ec2 authorize-security-group-ingress --group-id $EC2_SG --protocol tcp --port 22 --cidr 0.0.0.0/0

$INSTANCE_ID = aws ec2 run-instances --image-id $AMI_ID --instance-type t3.micro --key-name flask-asg-key --security-group-ids $EC2_SG --subnet-id $SUB_PUB1 --associate-public-ip-address --query "Instances[0].InstanceId" --output text

aws ec2 wait instance-running --instance-ids $INSTANCE_ID
$PUBLIC_IP = aws ec2 describe-instances --instance-ids $INSTANCE_ID --query "Reservations[0].Instances[0].PublicIpAddress" --output text
```

**Note:** launching into a public subnet + open SSH is intentionally different from the final
architecture — purely so this one throwaway instance can reach the internet and be debugged
directly. Reverted in step 7.

## 4. SSH in and manually install dependencies

```powershell
ssh -i flask-asg-project\flask-asg-key.pem ec2-user@$PUBLIC_IP
```

On the instance:

```bash
sudo yum update -y
sudo yum install -y python3-pip python3-devel
pip3 install flask gunicorn --user
```

Create `~/flask-app/app.py` with the corrected Flask app (health check + index route).

## 5. Test with the Flask dev server first

```bash
cd ~/flask-app
python3 app.py
```

From a **second, local** PowerShell window, temporarily open port 5000 publicly to test:

```powershell
aws ec2 authorize-security-group-ingress --group-id $EC2_SG --protocol tcp --port 5000 --cidr 0.0.0.0/0
```

```powershell
curl -UseBasicParsing http://$PUBLIC_IP:5000/
curl -UseBasicParsing http://$PUBLIC_IP:5000/health
```

Expected: `200 OK` with JSON on both. ✅ Confirmed working.

Stop the dev server (`Ctrl+C` in the SSH session) once confirmed.

## 6. Convert to a systemd service using gunicorn (production-style, survives reboot/crash)

```bash
pip3 install gunicorn --user
sudo cp /home/ec2-user/.local/bin/gunicorn /usr/local/bin/gunicorn

sudo tee /etc/systemd/system/flask-app.service << 'EOF'
[Unit]
Description=Flask Application
After=network.target

[Service]
User=ec2-user
WorkingDirectory=/home/ec2-user/flask-app
ExecStart=/usr/local/bin/gunicorn -w 2 -b 0.0.0.0:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable flask-app
sudo systemctl start flask-app
sudo systemctl status flask-app
```

Expected: `active (running)`, gunicorn master + 2 workers.

**Reboot test** (confirms self-healing — the entire point of using systemd):

```powershell
aws ec2 reboot-instances --instance-ids $INSTANCE_ID
```

Wait ~1 min, SSH back in, re-check `sudo systemctl status flask-app` → should show `active (running)`
again with no manual restart needed. ✅ Confirmed working.

## 7. Lock down security, then build the golden AMI

```powershell
aws ec2 revoke-security-group-ingress --group-id $EC2_SG --protocol tcp --port 5000 --cidr 0.0.0.0/0
```

```powershell
$NEW_AMI_ID = aws ec2 create-image --instance-id $INSTANCE_ID --name "flask-asg-golden-ami" --description "Amazon Linux 2023 with Flask, gunicorn, systemd service configured" --query "ImageId" --output text
```

Poll until ready:

```powershell
aws ec2 describe-images --image-ids $NEW_AMI_ID --query "Images[0].State" --output text
```

Wait for `available` (was `pending` at first).

## 8. Clean up the test instance

```powershell
aws ec2 terminate-instances --instance-ids $INSTANCE_ID
aws ec2 revoke-security-group-ingress --group-id $EC2_SG --protocol tcp --port 22 --cidr 0.0.0.0/0
```

**Verify final state of `ec2-sg`:** only port 5000 allowed, sourced from `$ALB_SG` — no public CIDR
rules remaining.

---

## Save to env.ps1

```powershell
"`$env:AMI_ID = `"$AMI_ID`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$env:NEW_AMI_ID = `"$NEW_AMI_ID`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

---

## Current state (end of Phase 3)

| Resource | ID variable | Notes |
|---|---|---|
| Golden AMI | `$NEW_AMI_ID` | Amazon Linux 2023 + Flask + gunicorn + systemd service, pre-baked (no internet needed at boot) |
| Base AMI | `$AMI_ID` | Plain Amazon Linux 2023 — no longer needed going forward |
| Test instance | `$INSTANCE_ID` | Terminated — was temporary only |
| Key pair | `flask-asg-key` | Used for manual SSH testing; production fleet will use SSM Session Manager instead |

**Verified working:** Flask app responds correctly on both `/` and `/health`; gunicorn survives
reboot without manual intervention; security group reverted to locked-down state (port 5000 from
ALB-sg only, no public SSH).

**Next phase (report's Phase 3 numbering — Application Load Balancer):** create target group, ALB,
and listener, using `$SUB_PUB1`, `$SUB_PUB2`, and `$ALB_SG`.
