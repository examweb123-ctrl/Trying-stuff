# Auto Scaling Web App — Setup Log (Report Phase 6: CloudWatch Alarms and Scaling Policies)

Profile used: `autoscaling-project`
Region: `us-east-1`
Depends on: `flask-asg` (Phase 5).

---

## 0. Restore session variables if needed

```powershell
$env:AWS_PROFILE = "autoscaling-project"
. .\flask-asg-project\scripts\env.ps1
```

---

## 1. Scaling policies (create before alarms — alarms reference these)

Scale-out (aggressive — adds 2 instances at once):

```powershell
$SCALE_OUT_ARN = aws autoscaling put-scaling-policy --auto-scaling-group-name flask-asg --policy-name scale-out --scaling-adjustment 2 --adjustment-type ChangeInCapacity --cooldown 300 --query "PolicyARN" --output text
```

Scale-in (conservative — removes 1 instance at a time):

```powershell
$SCALE_IN_ARN = aws autoscaling put-scaling-policy --auto-scaling-group-name flask-asg --policy-name scale-in --scaling-adjustment -1 --adjustment-type ChangeInCapacity --cooldown 300 --query "PolicyARN" --output text
```

**Design rationale (per report):** the asymmetry is intentional — better to briefly over-provision
during a spike than under-provision and degrade performance. 300s cooldown on both prevents rapid
oscillation between scale-out and scale-in.

---

## 2. CloudWatch alarms

High-CPU alarm → triggers scale-out. CPU > 70% average, sustained for 3 consecutive 1-minute
periods:

```powershell
aws cloudwatch put-metric-alarm --alarm-name flask-asg-high-cpu --metric-name CPUUtilization --namespace AWS/EC2 --statistic Average --period 60 --evaluation-periods 3 --threshold 70 --comparison-operator GreaterThanThreshold --dimensions Name=AutoScalingGroupName,Value=flask-asg --alarm-actions $SCALE_OUT_ARN
```

Low-CPU alarm → triggers scale-in. CPU < 30% average, sustained for 15 consecutive 1-minute
periods (much longer window — avoids scaling in during brief lulls):

```powershell
aws cloudwatch put-metric-alarm --alarm-name flask-asg-low-cpu --metric-name CPUUtilization --namespace AWS/EC2 --statistic Average --period 60 --evaluation-periods 15 --threshold 30 --comparison-operator LessThanThreshold --dimensions Name=AutoScalingGroupName,Value=flask-asg --alarm-actions $SCALE_IN_ARN
```

---

## 3. Verify

```powershell
aws cloudwatch describe-alarms --alarm-names flask-asg-high-cpu flask-asg-low-cpu --query "MetricAlarms[*].{Name:AlarmName,State:StateValue,Threshold:Threshold,Action:AlarmActions[0]}" --output table
```

Result: both alarms exist, each correctly wired to its matching scaling policy ARN. State
`INSUFFICIENT_DATA` on both — **expected**, clears once CloudWatch accumulates a few minutes of
real CPU metrics from the running instances.

---

## Save to env.ps1

```powershell
"`$SCALE_OUT_ARN = `"$SCALE_OUT_ARN`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
"`$SCALE_IN_ARN = `"$SCALE_IN_ARN`"" | Out-File -Append -Encoding utf8 flask-asg-project\scripts\env.ps1
```

---

## Current state (end of Report Phase 6)

| Resource | ARN variable | Trigger |
|---|---|---|
| Scale-out policy | `$SCALE_OUT_ARN` | +2 instances, 300s cooldown |
| Scale-in policy | `$SCALE_IN_ARN` | −1 instance, 300s cooldown |
| High-CPU alarm | `flask-asg-high-cpu` | CPU > 70% for 3 min → scale-out |
| Low-CPU alarm | `flask-asg-low-cpu` | CPU < 30% for 15 min → scale-in |

**All six of the report's phases are now complete.** Full architecture is live: VPC with public/private
subnets (no NAT — cost-saving deviation), security groups locking EC2 to ALB-only access, a golden
AMI with Flask+gunicorn pre-baked, an ALB load-balancing across 2 healthy instances, and CloudWatch-driven
auto scaling policies ready to react to real load.

**Next up — testing, not a new phase:** load test with Apache Bench to actually watch a scale-out
event happen live (new instance launches, registers with target group, starts receiving traffic), then
confirm scale-in brings it back down afterward. This is the report's section 7.2, and it's the moment
that proves the whole "auto scaling" part of the architecture, not just the fixed fleet.
