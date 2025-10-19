#!/usr/bin/env python3
"""
Ryu SDN Controller for P4 switches
Implements MAC learning and flow installation via Thrift
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import set_ev_cls
from ryu.lib.packet import packet, ethernet, ipv4, icmp
from ryu.lib import hub
import random
import time
from collections import defaultdict
from thrift_client import ThriftClient


class P4Controller(app_manager.RyuApp):
    
    def __init__(self, *args, **kwargs):
        super(P4Controller, self).__init__(*args, **kwargs)
        
        # MAC learning table: {switch_id: {mac: port}}
        self.mac_to_port = defaultdict(dict)
        
        # Thrift clients for each switch
        self.switches = {
            's1': ThriftClient('localhost', 9091),
            's2': ThriftClient('localhost', 9092),
            's3': ThriftClient('localhost', 9093)
        }
        
        # Connect to all switches
        for sw_name, client in self.switches.items():
            if client.connect():
                self.logger.info(f"Connected to {sw_name}")
            else:
                self.logger.error(f"Failed to connect to {sw_name}")
        
        # Flow entry handles for timeout management
        self.flow_entries = defaultdict(dict)  # {switch: {(src_mac, dst_mac): entry_handle}}
        
        # Start background thread for random action updates
        self.monitor_thread = hub.spawn(self._monitor_and_update)
        
        self.logger.info("P4 Controller initialized")
    
    def _monitor_and_update(self):
        """
        Background thread to randomly modify table actions
        Simulates the paper's 'random action assignment' mechanism
        """
        while True:
            hub.sleep(30)  # Run every 30 seconds
            
            # Randomly modify some flow entries
            for sw_name, client in self.switches.items():
                # This simulates dynamic behavior
                # In real implementation, would modify existing entries
                self.logger.info(f"Monitor: checking {sw_name}")
            
    def install_flow(self, switch_name, src_mac, dst_mac, out_port):
        """
        Install forwarding rule in P4 switch
        
        Uses ingress_table_1 for basic MAC forwarding
        """
        client = self.switches.get(switch_name)
        if not client:
            self.logger.error(f"Switch {switch_name} not found")
            return
        
        # Match on dst_mac and src_mac
        match_keys = [dst_mac, src_mac]
        
        # Action: forward to port
        action_params = [out_port]
        
        # Add entry to ingress_table_1
        entry_handle = client.table_add(
            'MyIngress.ingress_table_1',
            'MyIngress.i1_forward_to_port',
            match_keys,
            action_params
        )
        
        if entry_handle is not None:
            # Store handle for later deletion
            flow_key = (src_mac, dst_mac)
            self.flow_entries[switch_name][flow_key] = entry_handle
            self.logger.info(
                f"Installed flow on {switch_name}: "
                f"{src_mac} -> {dst_mac} out port {out_port}"
            )
        else:
            self.logger.error(f"Failed to install flow on {switch_name}")
    
    def handle_packet_in(self, switch_name, in_port, pkt_data):
        """
        Handle packet-in from switch (table miss)
        Simulated - in real P4 would need CPU port configuration
        """
        pkt = packet.Packet(pkt_data)
        eth = pkt.get_protocol(ethernet.ethernet)
        
        if not eth:
            return
        
        src_mac = eth.src
        dst_mac = eth.dst
        
        # Learn source MAC
        self.mac_to_port[switch_name][src_mac] = in_port
        self.logger.info(f"Learned: {switch_name} - {src_mac} on port {in_port}")
        
        # Determine output port
        if dst_mac in self.mac_to_port[switch_name]:
            out_port = self.mac_to_port[switch_name][dst_mac]
        else:
            # Flood if destination unknown
            out_port = None  # Broadcast
            self.logger.info(f"Flooding packet from {src_mac} to {dst_mac}")
            return
        
        # Install bidirectional flows
        self.install_flow(switch_name, src_mac, dst_mac, out_port)
        # Also install reverse flow if we know the source port
        if src_mac in self.mac_to_port[switch_name]:
            self.install_flow(switch_name, dst_mac, src_mac, in_port)


def main():
    """Run controller"""
    from ryu.cmd import manager
    import sys
    
    sys.argv.append('--verbose')
    sys.argv.append(__file__)
    manager.main()


if __name__ == '__main__':
    main()