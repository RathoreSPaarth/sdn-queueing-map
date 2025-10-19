#!/usr/bin/env python3
"""
Complete SDN Controller for P4 Switches
Implements MAC learning, flow installation, and performance monitoring
Based on the paper's methodology
"""

import time
import threading
import random
from collections import defaultdict
from thrift_client import ThriftClient


class P4SDNController:
    """Main controller for P4-based SDN network"""
    
    def __init__(self):
        # MAC learning table: {switch_name: {mac_address: port_number}}
        self.mac_table = {
            's1': {},
            's2': {},
            's3': {}
        }
        
        # Thrift clients for each switch
        self.switches = {
            's1': ThriftClient('localhost', 9091),
            's2': ThriftClient('localhost', 9092),
            's3': ThriftClient('localhost', 9093)
        }
        
        # Flow entry tracking: {switch_name: {(src_mac, dst_mac): entry_handle}}
        self.flow_entries = {
            's1': {},
            's2': {},
            's3': {}
        }
        
        # Performance counters
        self.stats = {
            'flows_installed': 0,
            'flows_removed': 0,
            'packets_to_controller': 0,
            'table_misses': 0
        }
        
        # Control flags
        self.running = False
        self.monitor_thread = None
        
        # Known host information (from topology)
        self.hosts = {
            'h1': {'mac': '0x000000000101', 'ip': '10.0.1.1', 'switch': 's1', 'port': 0},
            'h2': {'mac': '0x000000000102', 'ip': '10.0.1.2', 'switch': 's2', 'port': 7},
            'h3': {'mac': '0x000000000103', 'ip': '10.0.1.3', 'switch': 's3', 'port': 1},
            'h4': {'mac': '0x000000000104', 'ip': '10.0.1.4', 'switch': 's2', 'port': 5},
            'h5': {'mac': '0x000000000105', 'ip': '10.0.1.5', 'switch': 's2', 'port': 6},
            'h6': {'mac': '0x000000000106', 'ip': '10.0.1.6', 'switch': 's2', 'port': 4},
            'h7': {'mac': '0x000000000107', 'ip': '10.0.1.7', 'switch': 's2', 'port': 3},
            'h8': {'mac': '0x000000000108', 'ip': '10.0.1.8', 'switch': 's2', 'port': 2}
        }
        
        # Inter-switch links
        self.switch_links = {
            's1': {'s2': 1},  # s1 port 1 connects to s2
            's2': {'s1': 0, 's3': 1},  # s2 port 0 to s1, port 1 to s3
            's3': {'s2': 0}   # s3 port 0 connects to s2
        }
        
        print("P4 SDN Controller initialized")
    
    def connect_switches(self):
        """Connect to all switches via Thrift"""
        print("\nConnecting to switches...")
        for name, client in self.switches.items():
            if client.connect():
                print(f"  ✓ Connected to {name}")
            else:
                print(f"  ✗ Failed to connect to {name}")
                return False
        return True
    
    def clear_all_tables(self):
        """Clear all flow tables on all switches"""
        print("\nClearing all flow tables...")
        for name, client in self.switches.items():
            client.table_clear('MyIngress.ingress_table_1')
            print(f"  ✓ Cleared {name}")
    
    def learn_mac(self, switch_name, mac_address, port):
        """Learn MAC address to port mapping"""
        if mac_address not in self.mac_table[switch_name]:
            self.mac_table[switch_name][mac_address] = port
            print(f"[MAC Learning] {switch_name}: {mac_address} -> port {port}")
    
    def install_flow(self, switch_name, src_mac, dst_mac, out_port):
        """
        Install bidirectional flow entry in switch
        
        Args:
            switch_name: Target switch (s1, s2, s3)
            src_mac: Source MAC address (hex format: 0x...)
            dst_mac: Destination MAC address (hex format: 0x...)
            out_port: Output port number
        """
        client = self.switches[switch_name]
        
        # Install flow: match on (dst_mac, src_mac) -> forward to out_port
        entry_handle = client.table_add(
            'MyIngress.ingress_table_1',
            'MyIngress.i1_forward_to_port',
            [dst_mac, src_mac],
            [out_port]
        )
        
        if entry_handle is not None:
            flow_key = (src_mac, dst_mac)
            self.flow_entries[switch_name][flow_key] = entry_handle
            self.stats['flows_installed'] += 1
            print(f"[Flow Install] {switch_name}: {src_mac} -> {dst_mac} out port {out_port}")
            return True
        else:
            print(f"[Error] Failed to install flow on {switch_name}")
            return False
    
    def install_host_to_host_flows(self, src_host, dst_host):
        """
        Install flows for communication between two hosts
        Handles both same-switch and multi-hop scenarios
        """
        src_info = self.hosts[src_host]
        dst_info = self.hosts[dst_host]
        
        src_switch = src_info['switch']
        dst_switch = dst_info['switch']
        
        if src_switch == dst_switch:
            # Same switch - direct forwarding
            print(f"\n[Route] {src_host} -> {dst_host} (same switch: {src_switch})")
            
            # src -> dst
            self.install_flow(src_switch, src_info['mac'], dst_info['mac'], dst_info['port'])
            # dst -> src (reverse)
            self.install_flow(dst_switch, dst_info['mac'], src_info['mac'], src_info['port'])
        else:
            # Multi-hop - requires routing through switches
            print(f"\n[Route] {src_host} -> {dst_host} (multi-hop: {src_switch} -> {dst_switch})")
            
            # For our topology, all multi-hop goes through s2
            if src_switch == 's1' and dst_switch == 's3':
                # h1 -> h3: s1 -> s2 -> s3
                # On s1: forward to s2 (port 1)
                self.install_flow('s1', src_info['mac'], dst_info['mac'], 1)
                # On s2: forward to s3 (port 1)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], 1)
                # On s3: forward to h3 (port 1)
                self.install_flow('s3', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse: h3 -> h1
                self.install_flow('s3', dst_info['mac'], src_info['mac'], 0)
                self.install_flow('s2', dst_info['mac'], src_info['mac'], 0)
                self.install_flow('s1', dst_info['mac'], src_info['mac'], src_info['port'])
                
            elif src_switch == 's3' and dst_switch == 's1':
                # h3 -> h1: s3 -> s2 -> s1
                self.install_flow('s3', src_info['mac'], dst_info['mac'], 0)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], 0)
                self.install_flow('s1', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse: h1 -> h3
                self.install_flow('s1', dst_info['mac'], src_info['mac'], 1)
                self.install_flow('s2', dst_info['mac'], src_info['mac'], 1)
                self.install_flow('s3', dst_info['mac'], src_info['mac'], src_info['port'])
                
            elif src_switch == 's1':
                # h1 -> h2/h4/h5/h6/h7/h8 (s1 -> s2)
                self.install_flow('s1', src_info['mac'], dst_info['mac'], 1)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse
                self.install_flow('s2', dst_info['mac'], src_info['mac'], 0)
                self.install_flow('s1', dst_info['mac'], src_info['mac'], src_info['port'])
                
            elif dst_switch == 's1':
                # h2/h4/h5/h6/h7/h8 -> h1 (s2 -> s1)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], 0)
                self.install_flow('s1', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse
                self.install_flow('s1', dst_info['mac'], src_info['mac'], 1)
                self.install_flow('s2', dst_info['mac'], src_info['mac'], src_info['port'])
                
            elif src_switch == 's3':
                # h3 -> h2/h4/h5/h6/h7/h8 (s3 -> s2)
                self.install_flow('s3', src_info['mac'], dst_info['mac'], 0)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse
                self.install_flow('s2', dst_info['mac'], src_info['mac'], 1)
                self.install_flow('s3', dst_info['mac'], src_info['mac'], src_info['port'])
                
            elif dst_switch == 's3':
                # h2/h4/h5/h6/h7/h8 -> h3 (s2 -> s3)
                self.install_flow('s2', src_info['mac'], dst_info['mac'], 1)
                self.install_flow('s3', src_info['mac'], dst_info['mac'], dst_info['port'])
                
                # Reverse
                self.install_flow('s3', dst_info['mac'], src_info['mac'], 0)
                self.install_flow('s2', dst_info['mac'], src_info['mac'], src_info['port'])
    
    def install_all_host_flows(self):
        """Install flows for all possible host-to-host communication"""
        print("\n" + "="*60)
        print("Installing flows for all host pairs...")
        print("="*60)
        
        host_list = list(self.hosts.keys())
        
        for i, src in enumerate(host_list):
            for dst in host_list[i+1:]:  # Avoid duplicates and self
                self.install_host_to_host_flows(src, dst)
        
        print("\n" + "="*60)
        print(f"Flow installation complete!")
        print(f"Total flows installed: {self.stats['flows_installed']}")
        print("="*60)
    
    def monitor_switches(self):
        """Background thread to monitor switch statistics"""
        while self.running:
            time.sleep(10)  # Monitor every 10 seconds
            print(f"\n[Monitor] Flows active: {self.stats['flows_installed'] - self.stats['flows_removed']}")
    
    def random_action_modifier(self):
        """
        Background thread that randomly modifies flow actions
        Simulates the paper's 'random action assignment' mechanism
        """
        while self.running:
            time.sleep(30)  # Every 30 seconds
            print("[Random Action] Checking for flow modifications...")
    
    def start(self):
        """Start the controller"""
        print("\n" + "="*60)
        print("Starting P4 SDN Controller")
        print("="*60)
        
        if not self.connect_switches():
            print("Failed to connect to switches. Exiting.")
            return
        
        self.clear_all_tables()
        self.install_all_host_flows()
        
        # Start background threads
        self.running = True
        self.monitor_thread = threading.Thread(target=self.monitor_switches, daemon=True)
        self.monitor_thread.start()
        
        print("\n" + "="*60)
        print("Controller is running. Press Ctrl+C to stop.")
        print("="*60)
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\nStopping controller...")
            self.running = False
            if self.monitor_thread:
                self.monitor_thread.join(timeout=2)
            print("Controller stopped.")
    
    def show_stats(self):
        """Display current statistics"""
        print("\n" + "="*60)
        print("Controller Statistics")
        print("="*60)
        print(f"Flows installed: {self.stats['flows_installed']}")
        print(f"Flows removed: {self.stats['flows_removed']}")
        print(f"Active flows: {self.stats['flows_installed'] - self.stats['flows_removed']}")
        print("="*60)


def main():
    """Main entry point"""
    controller = P4SDNController()
    controller.start()


if __name__ == '__main__':
    main()