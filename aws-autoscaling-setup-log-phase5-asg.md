# Auto Scaling Web App — Setup Log (Report Phase 5: Auto Scaling Group)

Profile used: `autoscaling-project`
Region: `us-east-1`
Depends on: `$LT_ID` (Phase 4), `$SUB_PRI1`/`$SUB_PRI2` (Phase 1), `$TG_ARN` (Phase 3).

**Milestone: full stack confirmed working end-to-end in this phase** — ALB → 2 EC2 instances →
Flask/gunicorn, load balancing verified live.

---

## 0. Restore session variables if needed

```powershell
$env:AWS_PROFILE = "autoscaling-project"
. .\flask-asg-project\scripts\env.ps1
```

---

## 1. Create the Auto Scaling Group

```powershell
aws autoscaling create-auto-scaling-group `
  --auto-scaling-group-name flask-asg `
  --launch-template "LaunchTemplateId=$LT_ID,Version=1" `
  --min-size 2 --max-size 6 --desired-capacity 2 `
  --vpc-zone-identifier "$SUB_PRI1,$SUB_PRI2" `
  --target-group-arns $TG_ARN `
  --health-check-type ELB `
  --health-check-grace-period 300
```

(No output on success — normal. Verify separately.)

---

## 2. Known first-time issue: service-linked role access denied

Two instances launched successfully, but two more failed with:

```
Access denied when attempting to assume role
arn:aws:iam::...:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling.
Validating load balancer configuration failed.
```

This is AWS's own internal service-linked role that Auto Scaling uses to validate ALB/target group
config — separate from any role we created. It normally auto-creates on first use of Auto Scaling in
an account; the error suggests a propagation delay rather than a real misconfiguration.

**Attempted fix (role already existed):**
```powershell
aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com
```
→ `InvalidInput: Service role name AWSServiceRoleForAutoScaling has been taken`

**Resolution:** no action needed beyond waiting — the ASG automatically retried the failed launches
on its own and succeeded the second time around. A manual nudge was attempted via
`set-desired-capacity`, but a `ScalingActivityInProgress` error confirmed the ASG was already retrying
in the background. Waited ~1-2 minutes and it self-healed to the correct desired capacity of 2.

---

## 3. Verify

```powershell
aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names flask-asg --query "AutoScalingGroups[0].Instances[*].{ID:InstanceId,Health:HealthStatus,State:LifecycleState}" --output table
```

Result: 2 instances, both `Healthy` / `InService`.

```powershell
aws elbv2 describe-target-health --target-group-arn $TG_ARN --query "TargetHealthDescriptions[*].{Target:Target.Id,State:TargetHealth.State}" --output table
```

Confirmed both targets `healthy` from the ALB's own perspective too.

---

## 4. Live load-balancing test — confirmed working

```powershell
aws elbv2 describe-load-balancers --load-balancer-arns $ALB_ARN --query "LoadBalancers[0].DNSName" --output text
```

DNS: `flask-alb-1084061793.us-east-1.elb.amazonaws.com`

```powershell
curl -UseBasicParsing http://flask-alb-1084061793.us-east-1.elb.amazonaws.com/
```

Run repeatedly — `instance_id` in the JSON response alternated between
`ip-10-0-4-177.ec2.internal` and `ip-10-0-2-70.ec2.internal` across consecutive calls. **Confirms the
ALB is genuinely distributing traffic across both EC2 instances, in two different private subnets /
availability zones.**

---

## Current state (end of Report Phase 5)

| Resource | ID/Name | Notes |
|---|---|---|
| Auto Scaling Group | `flask-asg` | min 2 / desired 2 / max 6, spans both private subnets |
| Instance 1 | `i-0863119e202e38424` | private subnet, healthy, registered with ALB |
| Instance 2 | `i-0bbfc8242e11b8adc` | private subnet, healthy, registered with ALB |

**Verified end-to-end:** full request path working — internet → ALB (public subnets) → target group
→ EC2 instances (private subnets, no NAT) → gunicorn → Flask → JSON response, with real
round-robin distribution across instances.

**Next phase (Report Phase 6 — CloudWatch Alarms and Scaling Policies):** create high/low CPU
alarms and attach scale-out/scale-in policies to `flask-asg`, so the fleet actually grows and shrinks
automatically under load — the last piece to make this a true "auto scaling" architecture rather than
just a fixed 2-instance fleet behind a load balancer.
