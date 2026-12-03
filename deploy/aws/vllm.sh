#!/usr/bin/env bash
# The vLLM server on AWS (EC2 instance tagged Name=hrc-vllm, eu-north-1), reached through an SSH tunnel.
# Port 8010 is closed on AWS; only SSH (port 22, key-only login) is open, so this works from any network or laptop.
#
# Needs: the SSH key at ~/.ssh/hrc-vllm (or HRC_VLLM_KEY=/path/to/key) and the repo's .env (AWS_VLLM_API_KEY).
# start / stop / status also need the AWS CLI logged in (`aws login`); the tunnel itself does not.
#
#   ./deploy/aws/vllm.sh start            # start the instance, print its address (it changes on every start)
#   ./deploy/aws/vllm.sh tunnel [ADDRESS] # open the tunnel, point explanation-service at vLLM on AWS
#   ./deploy/aws/vllm.sh untunnel         # close the tunnel, point explanation-service back at this laptop
#   ./deploy/aws/vllm.sh stop             # stop the instance (only the disk is charged)
#   ./deploy/aws/vllm.sh status
set -euo pipefail
R=eu-north-1
LOCAL_PORT=8011                           # 8010 stays free for a vLLM running on the laptop itself
KEY="${HRC_VLLM_KEY:-$HOME/.ssh/hrc-vllm}"
cd "$(dirname "$0")/../.."
COMPOSE="docker compose -f docker-compose.agents.yml"
export COMPOSE_IGNORE_ORPHANS=true        # the hospital/central containers come from other compose files

set_env()    { grep -q "^$1=" .env && sed -i.bak "s|^$1=.*|$1=$2|" .env || echo "$1=$2" >> .env; rm -f .env.bak; }
unset_env()  { sed -i.bak "/^$1=/d" .env; rm -f .env.bak; }
instance()   { aws ec2 describe-instances --region $R \
                 --filters Name=tag:Name,Values=hrc-vllm Name=instance-state-name,Values=pending,running,stopping,stopped \
                 --query 'Reservations[0].Instances[0].InstanceId' --output text; }
address()    { aws ec2 describe-instances --region $R --instance-ids "$(instance)" \
                 --query 'Reservations[0].Instances[0].PublicIpAddress' --output text; }
tunnel_pid() { pgrep -f "ssh .*-L $LOCAL_PORT:localhost:8010" || true; }

case "${1:-status}" in
  start)
    aws ec2 start-instances --region $R --instance-ids "$(instance)" >/dev/null
    aws ec2 wait instance-running --region $R --instance-ids "$(instance)"
    # Short-lived credentials from `aws login`, so rag-service re-reads the policies from S3.
    eval "$(aws configure export-credentials --format env)"
    $COMPOSE up -d --force-recreate --no-deps rag-service >/dev/null && echo "rag-service -> s3://$(grep '^S3_BUCKET=' .env | cut -d= -f2-)"
    echo "instance running at $(address). vLLM needs 1-2 minutes to load. Then, on this or any other laptop:"
    echo "  ./deploy/aws/vllm.sh tunnel $(address)"
    ;;
  tunnel)
    host="${2:-$(address)}"
    [ -z "$(tunnel_pid)" ] || { echo "tunnel already open"; exit 0; }
    ssh -i "$KEY" -f -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 \
        -L "$LOCAL_PORT:localhost:8010" "ec2-user@$host"
    key=$(grep '^AWS_VLLM_API_KEY=' .env | cut -d= -f2-)
    echo -n "tunnel open, waiting for vLLM "
    until curl -sf -m 3 -H "Authorization: Bearer $key" "http://localhost:$LOCAL_PORT/v1/models" >/dev/null; do echo -n .; sleep 5; done
    echo " ready"
    # Warm-up: the first answer after a boot is slow, so make it now rather than during the demo.
    curl -s -m 60 -o /dev/null -H "Authorization: Bearer $key" -H 'Content-Type: application/json' \
      "http://localhost:$LOCAL_PORT/v1/chat/completions" \
      -d '{"model": "qwen2.5-0.5b-instruct", "messages": [{"role": "user", "content": "hello"}], "max_tokens": 5}'
    set_env VLLM_URL "http://host.docker.internal:$LOCAL_PORT/v1"
    set_env VLLM_MODEL "qwen2.5-0.5b-instruct"
    set_env VLLM_API_KEY "$key"
    $COMPOSE up -d --force-recreate --no-deps explanation-service >/dev/null
    echo "explanation-service -> vLLM on AWS (through the tunnel on localhost:$LOCAL_PORT)"
    ;;
  untunnel)
    pid=$(tunnel_pid); [ -z "$pid" ] || kill $pid
    unset_env VLLM_URL; unset_env VLLM_MODEL; unset_env VLLM_API_KEY
    $COMPOSE up -d --force-recreate --no-deps explanation-service >/dev/null
    echo "tunnel closed, explanation-service -> vLLM on this laptop (port 8010)"
    ;;
  stop)
    aws ec2 stop-instances --region $R --instance-ids "$(instance)" >/dev/null
    aws ec2 wait instance-stopped --region $R --instance-ids "$(instance)"
    echo "stopped (run '$0 untunnel' if a tunnel was still open)"
    ;;
  status)
    aws ec2 describe-instances --region $R --instance-ids "$(instance)" \
      --query 'Reservations[0].Instances[0].[InstanceId,InstanceType,State.Name,PublicIpAddress]' --output text
    echo "tunnel: $([ -n "$(tunnel_pid)" ] && echo open || echo closed)"
    ;;
  *) echo "usage: $0 start|tunnel [ADDRESS]|untunnel|stop|status"; exit 1 ;;
esac
