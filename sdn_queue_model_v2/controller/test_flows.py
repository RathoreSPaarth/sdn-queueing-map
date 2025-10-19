#!/usr/bin/env python3
"""
Test script to manually install flows - CORRECTED VERSION
"""

from thrift_client import ThriftClient
import time

def install_test_flows():
    """Install basic forwarding flows for h8 <-> h4 communication"""
    
    print("Installing test flows...")
    
    s2 = ThriftClient('localhost', 9092)
    if not s2.connect():
        print("Failed to connect to S2")
        return
    
    # Clear existing entries
    print("\nClearing tables...")
    s2.table_clear('MyIngress.ingress_table_1')
    time.sleep(1)
    
    print("\nInstalling h8 <-> h4 flows...")
    
    # h8 -> h4: Use HEX format with 0x prefix
    print("Flow 1: h8 -> h4")
    s2.table_add(
        'MyIngress.ingress_table_1',
        'MyIngress.i1_forward_to_port',
        ['0x000000000104', '0x000000000108'],  # dst=h4, src=h8 (HEX format!)
        [5]  # port 5
    )
    
    # h4 -> h8
    print("Flow 2: h4 -> h8")
    s2.table_add(
        'MyIngress.ingress_table_1',
        'MyIngress.i1_forward_to_port',
        ['0x000000000108', '0x000000000104'],  # dst=h8, src=h4
        [2]  # port 2
    )
    
    time.sleep(1)
    
    print("\n" + "="*60)
    print("Flows installed successfully!")
    print("="*60)
    print("\nTest with:")
    print("  h8 arp -s 10.0.1.4 00:00:00:00:01:04")
    print("  h4 arp -s 10.0.1.8 00:00:00:00:01:08")
    print("  h8 ping -c 3 10.0.1.4")

if __name__ == '__main__':
    install_test_flows()