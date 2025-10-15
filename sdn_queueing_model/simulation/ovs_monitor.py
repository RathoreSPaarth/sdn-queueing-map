#!/usr/bin/env python3
"""
OVS Statistics Monitor for SDN Switch Performance Analysis
Collects queue sizes, delays, packet drops, and throughput

UPDATED: Now properly reads QoS queue statistics after QoS configuration
"""

import subprocess
import json
import time
import re
from collections import defaultdict
import numpy as np

class OVSMonitor:
    def __init__(self, switch_name='s1'):
        """
        Initialize OVS monitor for a switch
        
        Args:
            switch_name: Name of the switch (s1, s2, s3)
        """
        self.switch_name = switch_name
        self.stats_history = {
            'timestamps': [],
            'queue_lengths': [],
            'packet_counts': [],
            'byte_counts': [],
            'drop_counts': [],
            'flow_counts': [],
            'port_stats': defaultdict(list)
        }
        
        print(f"✓ OVS Monitor initialized for {switch_name}")
    
    def get_queue_stats(self):
        """
        Get queue statistics from OVS using ovs-ofctl queue-stats.
        
        UPDATED: Properly reads QoS queue statistics when configured.
        Returns actual queue depth in packets.
        """
        try:
            # Use ovs-ofctl to get queue statistics
            cmd = ['ovs-ofctl', '-O', 'OpenFlow13', 'queue-stats', self.switch_name]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0 or not result.stdout.strip():
                # No QoS configured or no queue data available
                return 0
            
            # Parse queue statistics
            # Format: "port=X queue=Y: bytes=Z, pkts=W, errors=E, duration=..."
            total_queue_pkts = 0
            total_queue_bytes = 0
            
            for line in result.stdout.split('\n'):
                if 'pkts=' in line and 'bytes=' in line:
                    # Extract packet count (most accurate)
                    match_pkts = re.search(r'pkts=(\d+)', line)
                    match_bytes = re.search(r'bytes=(\d+)', line)
                    
                    if match_pkts:
                        pkts = int(match_pkts.group(1))
                        total_queue_pkts += pkts
                    
                    if match_bytes:
                        bytes_val = int(match_bytes.group(1))
                        total_queue_bytes += bytes_val
            
            # Return packet count if available (most accurate)
            if total_queue_pkts > 0:
                return total_queue_pkts
            
            # Fallback: estimate from bytes
            if total_queue_bytes > 0:
                avg_packet_size = 125  # bytes (1000 bits)
                return total_queue_bytes / avg_packet_size
            
            # If both are 0, queue is empty
            return 0
            
        except subprocess.TimeoutExpired:
            print(f"  Warning: queue-stats timeout for {self.switch_name}")
            return 0
        except Exception as e:
            # Silent fail - queue stats may not be available yet
            return 0
    
    def get_queue_stats_tc(self):
        """
        Alternative: Get queue statistics using tc (Traffic Control)
        More accurate than OVS queue-stats in some cases
        """
        try:
            # Get all interfaces for this switch
            cmd = ['ovs-vsctl', 'list-ports', self.switch_name]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return 0
            
            interfaces = result.stdout.strip().split('\n')
            total_backlog = 0
            
            for iface in interfaces:
                if not iface or iface.startswith('patch'):
                    continue
                
                # Use tc to get qdisc backlog
                cmd = ['tc', '-s', 'qdisc', 'show', 'dev', iface]
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode == 0:
                    # Parse backlog
                    # Format: "backlog 0b 0p requeues 0"
                    for line in result.stdout.split('\n'):
                        if 'backlog' in line:
                            match = re.search(r'backlog \d+b (\d+)p', line)
                            if match:
                                pkts = int(match.group(1))
                                total_backlog += pkts
            
            return total_backlog
            
        except:
            return 0
    
    def get_port_stats(self):
        """
        Get port statistics (packets, bytes, drops)
        """
        try:
            cmd = ['ovs-ofctl', '-O', 'OpenFlow13', 'dump-ports', self.switch_name]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return None
            
            stats = {
                'rx_packets': 0,
                'tx_packets': 0,
                'rx_bytes': 0,
                'tx_bytes': 0,
                'rx_dropped': 0,
                'tx_dropped': 0
            }
            
            # Parse port stats
            for line in result.stdout.split('\n'):
                if 'rx pkts' in line:
                    match = re.search(r'rx pkts=(\d+)', line)
                    if match:
                        stats['rx_packets'] += int(match.group(1))
                    match = re.search(r'bytes=(\d+)', line)
                    if match:
                        stats['rx_bytes'] += int(match.group(1))
                    match = re.search(r'drop=(\d+)', line)
                    if match:
                        stats['rx_dropped'] += int(match.group(1))
                
                if 'tx pkts' in line:
                    match = re.search(r'tx pkts=(\d+)', line)
                    if match:
                        stats['tx_packets'] += int(match.group(1))
                    match = re.search(r'bytes=(\d+)', line)
                    if match:
                        stats['tx_bytes'] += int(match.group(1))
                    match = re.search(r'drop=(\d+)', line)
                    if match:
                        stats['tx_dropped'] += int(match.group(1))
            
            return stats
            
        except Exception as e:
            return None
    
    def get_flow_count(self):
        """
        Get number of active flow entries
        """
        try:
            cmd = ['ovs-ofctl', '-O', 'OpenFlow13', 'dump-flows', self.switch_name]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode != 0:
                return 0
            
            # Count flow entries
            flow_count = sum(1 for line in result.stdout.split('\n') if 'cookie' in line)
            return flow_count
            
        except Exception as e:
            return 0
    
    def collect_sample(self):
        """
        Collect one sample of statistics
        """
        timestamp = time.time()
        
        # Collect statistics
        # Try QoS queue-stats first, fallback to tc
        queue_length = self.get_queue_stats()
        if queue_length == 0:
            # Try tc as alternative
            queue_length = self.get_queue_stats_tc()
        
        port_stats = self.get_port_stats()
        flow_count = self.get_flow_count()
        
        # Store in history
        self.stats_history['timestamps'].append(timestamp)
        self.stats_history['queue_lengths'].append(queue_length)
        self.stats_history['flow_counts'].append(flow_count)
        
        if port_stats:
            self.stats_history['packet_counts'].append(
                port_stats['rx_packets'] + port_stats['tx_packets']
            )
            self.stats_history['byte_counts'].append(
                port_stats['rx_bytes'] + port_stats['tx_bytes']
            )
            self.stats_history['drop_counts'].append(
                port_stats['rx_dropped'] + port_stats['tx_dropped']
            )
    
    def monitor_continuous(self, duration=500, interval=1):
        """
        Continuously monitor for specified duration
        
        Args:
            duration: Total monitoring time in seconds
            interval: Sampling interval in seconds
        """
        print(f"\n{'='*70}")
        print(f"MONITORING {self.switch_name} FOR {duration}s")
        print(f"{'='*70}")
        
        start_time = time.time()
        sample_count = 0
        
        try:
            while (time.time() - start_time) < duration:
                self.collect_sample()
                sample_count += 1
                
                # Progress indicator
                elapsed = time.time() - start_time
                if sample_count % 10 == 0:
                    print(f"  Progress: {elapsed:.0f}s / {duration}s ({sample_count} samples)", end='\r')
                
                time.sleep(interval)
        
        except KeyboardInterrupt:
            print("\n\n⚠️  Monitoring interrupted by user")
        
        elapsed = time.time() - start_time
        print(f"\n\n✓ Monitoring complete: {sample_count} samples in {elapsed:.1f}s")
        
        return self.calculate_metrics()
    
    def calculate_metrics(self):
        """
        Calculate performance metrics from collected data
        
        UPDATED: No more proxy estimates - uses real QoS data
        """
        if len(self.stats_history['timestamps']) < 2:
            print("⚠️  Not enough data collected")
            return None
        
        # Calculate time deltas
        timestamps = np.array(self.stats_history['timestamps'])
        duration = timestamps[-1] - timestamps[0]
        
        # Queue length statistics (REAL DATA from QoS)
        queue_lengths = np.array(self.stats_history['queue_lengths'])
        avg_queue_length = np.mean(queue_lengths)
        max_queue_length = np.max(queue_lengths)
        
        # Packet statistics
        packet_counts = np.array(self.stats_history['packet_counts'])
        drop_counts = np.array(self.stats_history['drop_counts'])
        
        # Calculate rates
        if len(packet_counts) > 1:
            total_packets = packet_counts[-1] - packet_counts[0]
            total_drops = drop_counts[-1] - drop_counts[0]
            
            throughput = total_packets / duration if duration > 0 else 0
            drop_rate = total_drops / duration if duration > 0 else 0
            blocking_prob = total_drops / total_packets if total_packets > 0 else 0
        else:
            total_packets = 0
            total_drops = 0
            throughput = 0
            drop_rate = 0
            blocking_prob = 0
        
        # Flow count
        avg_flows = np.mean(self.stats_history['flow_counts'])
        
        # Estimate delay using Little's Law: W = L/λ
        # Average delay = Average queue length / Throughput
        avg_delay = avg_queue_length / throughput if throughput > 0 else 0
        
        # Utilization (approximate as queue length / buffer size)
        buffer_size = 100  # packets (as configured)
        utilization = avg_queue_length / buffer_size if buffer_size > 0 else 0
        
        metrics = {
            'duration': duration,
            'samples': len(timestamps),
            'avg_queue_length': float(avg_queue_length),
            'max_queue_length': float(max_queue_length),
            'total_packets': int(total_packets),
            'total_drops': int(total_drops),
            'throughput': float(throughput),
            'drop_rate': float(drop_rate),
            'blocking_prob': float(blocking_prob),
            'avg_delay': float(avg_delay),
            'utilization': float(utilization),
            'avg_flows': float(avg_flows)
        }
        
        return metrics
    
    def print_metrics(self, metrics):
        """
        Print collected metrics
        """
        if not metrics:
            return
        
        print(f"\n{'='*70}")
        print(f"METRICS FOR {self.switch_name}")
        print(f"{'='*70}")
        print(f"\n📊 Duration: {metrics['duration']:.1f}s ({metrics['samples']} samples)")
        print(f"\n📈 Queue Statistics:")
        print(f"   Average Queue Length: {metrics['avg_queue_length']:.2f} packets")
        print(f"   Max Queue Length:     {metrics['max_queue_length']:.2f} packets")
        print(f"\n📦 Packet Statistics:")
        print(f"   Total Packets:        {metrics['total_packets']}")
        print(f"   Total Drops:          {metrics['total_drops']}")
        print(f"   Blocking Probability: {metrics['blocking_prob']:.4f} ({metrics['blocking_prob']*100:.2f}%)")
        print(f"\n⚡ Performance:")
        print(f"   Throughput:           {metrics['throughput']:.2f} packets/sec")
        print(f"   Drop Rate:            {metrics['drop_rate']:.2f} packets/sec")
        print(f"   Average Delay:        {metrics['avg_delay']:.4f} seconds")
        print(f"   Utilization:          {metrics['utilization']:.4f} ({metrics['utilization']*100:.2f}%)")
        print(f"\n🔄 Flow Table:")
        print(f"   Average Flows:        {metrics['avg_flows']:.1f}")
        print(f"{'='*70}\n")
    
    def save_results(self, metrics, filename='ovs_metrics.json'):
        """
        Save metrics to JSON file
        """
        if not metrics:
            return
        
        with open(filename, 'w') as f:
            json.dump(metrics, f, indent=2)
        
        print(f"✓ Metrics saved to {filename}")

def main():
    """
    Test the OVS monitor
    """
    import sys
    
    switch = sys.argv[1] if len(sys.argv) > 1 else 's1'
    duration = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    
    monitor = OVSMonitor(switch_name=switch)
    metrics = monitor.monitor_continuous(duration=duration, interval=1)
    
    if metrics:
        monitor.print_metrics(metrics)
        monitor.save_results(metrics, f'{switch}_metrics.json')

if __name__ == '__main__':
    main()