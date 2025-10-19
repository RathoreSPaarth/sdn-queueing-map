#!/bin/bash
# Configure egress queue rates on P4 switches

SERVICE_RATE=$1

if [ -z "$SERVICE_RATE" ]; then
    echo "Usage: $0 <service_rate_pps>"
    exit 1
fi

echo "Configuring all switches with service rate: ${SERVICE_RATE} pps"

# Configure all egress queues on all switches
for switch_port in 9091 9092 9093; do
    echo "Configuring switch on port ${switch_port}..."
    echo "set_queue_rate ${SERVICE_RATE}" | simple_switch_CLI --thrift-port ${switch_port}
    echo "set_queue_depth 100" | simple_switch_CLI --thrift-port ${switch_port}
done

echo "Queue configuration complete!"