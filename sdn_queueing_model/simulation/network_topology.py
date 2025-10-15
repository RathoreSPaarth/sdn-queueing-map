#!/usr/bin/env python3
"""
Mininet topology for SDN switch queueing model validation

UPDATED: Now supports both SR30 and SR50 service rates via parameter

With PROPER MAP traffic generation matching the paper's methodology.
"""

from mininet.net import Mininet
from mininet.node import RemoteController, OVSKernelSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.clean import cleanup
from mininet.link import TCLink
import time
import subprocess
import random
import json
from datetime import datetime

class SDNTopology:

    def __init__(self, controller_ip='127.0.0.1', controller_port=6653, service_rate=30):
        """
        Initialize SDN topology
        
        Args:
            controller_ip: Controller IP address
            controller_port: Controller port
            service_rate: Service rate in packets/second (30 or 50)
        """
        self.controller_ip = controller_ip
        self.controller_port = controller_port
        self.service_rate = service_rate  # NEW: Store service rate
        self.net = None
        self.traffic_stats = {
            'total_packets': 0,
            'packets_per_host': {},
            'start_time': None,
            'end_time': None,
            'arrival_rate': 0,
            'duration': 0,
            'service_rate': service_rate  # Store in stats
        }

    def create_topology(self):
        """Create network topology as per Figure 17: 3 switches, 8 hosts"""
        cleanup()

        info('*** Creating Mininet network\n')
        self.net = Mininet(
            controller=RemoteController,
            switch=OVSKernelSwitch,
            link=TCLink,
            autoSetMacs=True
        )

        try:
            # Add controller
            info(f'*** Adding controller at {self.controller_ip}:{self.controller_port}\n')
            c0 = self.net.addController(
                'c0',
                controller=RemoteController,
                ip=self.controller_ip,
                port=self.controller_port
            )

            # Add switches
            info('*** Adding switches\n')
            s1 = self.net.addSwitch('s1', protocols='OpenFlow13')
            s2 = self.net.addSwitch('s2', protocols='OpenFlow13')
            s3 = self.net.addSwitch('s3', protocols='OpenFlow13')

            # Add hosts
            info('*** Adding hosts\n')
            h1 = self.net.addHost('h1', ip='10.0.0.1/24')
            h2 = self.net.addHost('h2', ip='10.0.0.2/24')
            h3 = self.net.addHost('h3', ip='10.0.0.3/24')
            h4 = self.net.addHost('h4', ip='10.0.0.4/24')
            h5 = self.net.addHost('h5', ip='10.0.0.5/24')
            h6 = self.net.addHost('h6', ip='10.0.0.6/24')
            h7 = self.net.addHost('h7', ip='10.0.0.7/24')
            h8 = self.net.addHost('h8', ip='10.0.0.8/24')

            # Calculate bandwidth based on service rate
            # Service rate (packets/s) × packet size (1000 bits) = bandwidth (bps)
            bandwidth_kbps = self.service_rate  # Already in kbps since 1 pkt = 1000 bits
            bandwidth_mbps = bandwidth_kbps / 1000.0  # Convert to Mbps for Mininet
            
            # Create links with bandwidth and buffer settings
            info(f'*** Creating links - SERVICE RATE: SR{self.service_rate}\n')
            info(f'*** Host links: 100 Mbps, 100-packet buffers\n')
            info(f'*** Inter-switch links: {bandwidth_kbps} kbps ({self.service_rate} pkt/s), 100-packet buffers\n')
            
            # Host-to-switch links - HIGH bandwidth, LARGE buffer (as per paper)
            self.net.addLink(h1, s1, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h3, s3, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            
            # All other hosts connect to the central switch s2
            self.net.addLink(h2, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h4, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h5, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h6, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h7, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            self.net.addLink(h8, s2, bw=100, delay='1ms', max_queue_size=100, use_htb=True)
            
            # Switch-to-switch links - BOTTLENECK based on service rate
            info(f'*** BOTTLENECK: {bandwidth_mbps} Mbps ({bandwidth_kbps} kbps) inter-switch links\n')
            self.net.addLink(s1, s2, bw=bandwidth_mbps, delay='2ms', max_queue_size=100, use_htb=True)
            self.net.addLink(s2, s3, bw=bandwidth_mbps, delay='2ms', max_queue_size=100, use_htb=True)

            # Start network
            info('*** Starting network\n')
            self.net.build()
            c0.start()
            s1.start([c0])
            s2.start([c0])
            s3.start([c0])

            # Configure switches for multiple tables
            info('*** Configuring switches for multiple flow tables\n')
            self._configure_switch_tables(s1, s2, s3)

            # Configure QoS for queue monitoring
            info('*** Configuring QoS for queue depth monitoring\n')
            self._configure_qos(bandwidth_kbps)

            info('*** Waiting for switches to connect to controller...\n')
            time.sleep(5)

            info('*** Network ready!\n')
            return True

        except Exception as e:
            info(f'*** Error: {str(e)}\n')
            return False

    def _configure_switch_tables(self, *switches):
        """Configure switches to support multiple flow tables"""
        for switch in switches:
            cmd = f'ovs-vsctl set bridge {switch.name} protocols=OpenFlow13'
            subprocess.call(cmd, shell=True)
            info(f'  {switch.name} configured for OpenFlow 1.3\n')

    def _configure_qos(self, bandwidth_kbps):
        """
        Configure QoS on all switch ports to enable queue monitoring
        
        Args:
            bandwidth_kbps: Bandwidth in kbps (30 or 50)
        """
        info('*** Configuring QoS policies for queue monitoring\n')
        
        # Convert kbps to bps for QoS configuration
        bandwidth_bps = int(bandwidth_kbps * 1000)
        
        for switch in self.net.switches:
            switch_name = switch.name
            
            try:
                # Get all ports for this switch
                result = subprocess.run(
                    ['ovs-vsctl', 'list-ports', switch_name],
                    capture_output=True,
                    text=True,
                    check=True
                )
                ports = [p.strip() for p in result.stdout.strip().split('\n') if p.strip()]
                
                qos_configured = 0
                
                for port in ports:
                    # Skip patch ports
                    if port.startswith('patch'):
                        continue
                    
                    try:
                        # Create QoS policy matching the service rate
                        qos_cmd = [
                            'ovs-vsctl', 
                            '--', 'set', 'Port', port, 'qos=@newqos',
                            '--', '--id=@newqos', 'create', 'QoS', 
                            'type=linux-htb',
                            f'other-config:max-rate={bandwidth_bps}',
                            'queues:0=@q0',
                            '--', '--id=@q0', 'create', 'Queue',
                            f'other-config:min-rate={bandwidth_bps // 3}',
                            f'other-config:max-rate={bandwidth_bps}',
                            'other-config:burst=125000'  # 100 packets × 1250 bytes
                        ]
                        
                        subprocess.run(
                            qos_cmd,
                            capture_output=True,
                            check=True,
                            stderr=subprocess.DEVNULL
                        )
                        qos_configured += 1
                        
                    except subprocess.CalledProcessError:
                        pass
                
                if qos_configured > 0:
                    info(f'  {switch_name}: QoS configured on {qos_configured} ports ({bandwidth_kbps} kbps)\n')
                else:
                    info(f'  {switch_name}: Warning - no ports configured\n')
                    
            except subprocess.CalledProcessError as e:
                info(f'  {switch_name}: Could not list ports: {e}\n')
            except Exception as e:
                info(f'  {switch_name}: QoS configuration error: {e}\n')
        
        info('*** QoS configuration complete\n')
        
        # Verify QoS is working
        time.sleep(1)
        self._verify_qos()

    def _verify_qos(self):
        """Verify that QoS configuration is working"""
        info('*** Verifying QoS configuration...\n')
        
        try:
            # Check if QoS entries exist
            result = subprocess.run(
                ['ovs-vsctl', 'list', 'QoS'],
                capture_output=True,
                text=True
            )
            
            if result.stdout.strip():
                qos_count = result.stdout.count('_uuid')
                info(f'  ✓ Found {qos_count} QoS policies\n')
                
                # Test queue-stats on first switch
                result = subprocess.run(
                    ['ovs-ofctl', '-O', 'OpenFlow13', 'queue-stats', 's1'],
                    capture_output=True,
                    text=True
                )
                
                if result.stdout.strip():
                    info(f'  ✓ Queue statistics are accessible\n')
                else:
                    info(f'  ⚠ Warning: Queue statistics empty (might populate during traffic)\n')
            else:
                info(f'  ⚠ Warning: No QoS policies found - queue monitoring may not work\n')
                
        except Exception as e:
            info(f'  ⚠ Warning: Could not verify QoS: {e}\n')

    def generate_traffic(self, duration=500, arrival_rate=300):
        """
        Generate MAP-like bursty traffic matching paper's methodology
        
        Args:
            duration: Total duration in seconds (paper uses 500s)
            arrival_rate: Arrival rate in kbps (100-1300 as per paper)
        """
        if not self.net:
            info('*** Network not created yet\n')
            return

        info(f'\n*** Generating MAP traffic for {duration}s at {arrival_rate} kbps\n')
        info(f'*** Implementation: 2-phase MAP with moderate burstiness\n')
        info(f'*** Bottleneck: {self.service_rate} kbps inter-switch links (SR{self.service_rate} = {self.service_rate} pkt/s)\n')
        
        hosts = [self.net.get(f'h{i}') for i in range(1, 9)]
        
        # Initialize statistics
        self.traffic_stats['start_time'] = datetime.now().isoformat()
        self.traffic_stats['arrival_rate'] = arrival_rate
        self.traffic_stats['duration'] = duration
        for i in range(1, 9):
            self.traffic_stats['packets_per_host'][f'h{i}'] = 0
        
        start_time = time.time()
        
        # Proper rate calculation
        packet_size_bits = 1000
        base_packets_per_sec = (arrival_rate * 1000.0) / packet_size_bits
        
        info(f'*** Base packet rate: {base_packets_per_sec:.2f} packets/sec\n')
        info(f'*** Link capacity: {self.service_rate} packets/sec ({self.service_rate} kbps)\n')
        info(f'*** Average utilization: {(arrival_rate/self.service_rate)*100:.0f}%\n')
        
        # Moderate burst parameters
        phase = 0
        phase_rates = {
            0: base_packets_per_sec * 0.3,   # Low phase (30%)
            1: base_packets_per_sec * 1.7    # Burst phase (170%)
        }
        
        # Standard MAP transition probability
        phase_transition_prob = 0.2
        
        # Standard time slot duration
        time_slot_duration = 0.1  # 100ms
        
        traffic_count = 0
        phase_switches = 0
        time_in_phase = {0: 0, 1: 0}
        
        info(f'\n*** Traffic Generation Parameters:\n')
        info(f'*** Phase 0 rate: {phase_rates[0]:.2f} pkt/s (30% of average)\n')
        info(f'*** Phase 1 rate: {phase_rates[1]:.2f} pkt/s (170% of average)\n')
        info(f'*** Time slot: {time_slot_duration*1000:.0f}ms\n')
        info(f'*** Transition probability: {phase_transition_prob*100:.0f}%\n\n')
        
        try:
            while time.time() - start_time < duration:
                slot_start = time.time()
                
                # Get current phase rate
                current_rate = phase_rates[phase]
                
                # Number of packets to send in this time slot
                packets_in_slot = int(current_rate * time_slot_duration)
                
                # Add Poisson variation
                if packets_in_slot > 0:
                    packets_in_slot = max(0, int(random.gauss(packets_in_slot, packets_in_slot * 0.3)))
                
                # Send packets for this time slot
                for _ in range(packets_in_slot):
                    # Random source and destination
                    src = random.choice(hosts)
                    dst = random.choice([h for h in hosts if h != src])
                    
                    # Send packet with correct size (1000 bits = 125 bytes)
                    # Using -s 117 because ICMP header adds 8 bytes
                    src.cmd(f'ping -c 1 -s 117 -W 1 {dst.IP()} > /dev/null 2>&1 &')
                    
                    traffic_count += 1
                    self.traffic_stats['packets_per_host'][src.name] += 1
                    
                    # Small delay between packets in same time slot
                    if packets_in_slot > 1:
                        time.sleep(0.001)
                
                # Track time spent in each phase
                time_in_phase[phase] += time_slot_duration
                
                # Phase transition
                if random.random() < phase_transition_prob:
                    old_phase = phase
                    phase = 1 - phase
                    phase_switches += 1
                    info(f'  [Phase transition {old_phase}→{phase} at {time.time()-start_time:.1f}s]\n')
                
                # Progress indicator
                if int((time.time() - start_time) / 1.0) != int((time.time() - start_time - time_slot_duration) / 1.0):
                    elapsed = time.time() - start_time
                    current_throughput = traffic_count / elapsed if elapsed > 0 else 0
                    progress = (elapsed / duration) * 100
                    info(f'  [{elapsed:.0f}s/{duration}s ({progress:.1f}%)] '
                         f'Packets: {traffic_count}, '
                         f'Rate: {current_throughput:.1f} pkt/s, '
                         f'Phase: {phase}, '
                         f'Switches: {phase_switches}\n')
                
                # Sleep for remainder of time slot
                elapsed_in_slot = time.time() - slot_start
                if elapsed_in_slot < time_slot_duration:
                    time.sleep(time_slot_duration - elapsed_in_slot)

        except KeyboardInterrupt:
            info('\n*** Traffic generation interrupted by user\n')

        # Final statistics
        self.traffic_stats['end_time'] = datetime.now().isoformat()
        self.traffic_stats['total_packets'] = traffic_count
        
        elapsed = time.time() - start_time
        actual_rate = traffic_count / elapsed if elapsed > 0 else 0
        
        info(f'\n{"="*70}\n')
        info(f'*** TRAFFIC GENERATION COMPLETE ***\n')
        info(f'{"="*70}\n')
        info(f'Total packets sent: {traffic_count}\n')
        info(f'Duration: {elapsed:.1f}s (target: {duration}s)\n')
        info(f'Target rate: {base_packets_per_sec:.2f} pkt/s\n')
        info(f'Actual rate: {actual_rate:.2f} pkt/s\n')
        info(f'Rate accuracy: {(actual_rate/base_packets_per_sec)*100:.1f}%\n')
        info(f'\nPhase statistics:\n')
        info(f'  Phase switches: {phase_switches}\n')
        info(f'  Time in Phase 0 (low): {time_in_phase[0]:.1f}s ({time_in_phase[0]/elapsed*100:.1f}%)\n')
        info(f'  Time in Phase 1 (high): {time_in_phase[1]:.1f}s ({time_in_phase[1]/elapsed*100:.1f}%)\n')
        info(f'\nPer-host breakdown:\n')
        for host in sorted(self.traffic_stats['packets_per_host'].keys()):
            count = self.traffic_stats['packets_per_host'][host]
            percent = (count / traffic_count * 100) if traffic_count > 0 else 0
            info(f'  {host}: {count:6d} packets ({percent:.1f}%)\n')
        info(f'{"="*70}\n')
        
        # Save statistics to file
        self._save_traffic_stats()

    def _save_traffic_stats(self):
        """Save traffic statistics to JSON file"""
        try:
            filename = f'traffic_stats_{self.traffic_stats["arrival_rate"]}kbps_SR{self.service_rate}.json'
            with open(filename, 'w') as f:
                json.dump(self.traffic_stats, f, indent=2)
            info(f'\n*** Traffic statistics saved to {filename}\n')
        except Exception as e:
            info(f'\n*** Warning: Could not save statistics: {str(e)}\n')

    def test_connectivity(self):
        """Test basic connectivity"""
        if not self.net:
            return

        info('\n*** Testing connectivity\n')
        result = self.net.pingAll(timeout='1')
        info(f'*** Ping result: {result}% dropped\n')

    def collect_stats(self):
        """Collect statistics from switches"""
        if not self.net:
            return

        info('\n*** Collecting switch statistics\n')
        
        stats = {}
        for switch in self.net.switches:
            info(f'\n  Statistics for {switch.name}:\n')
            stats[switch.name] = {}
            
            # Flow table stats
            try:
                cmd = f'ovs-ofctl -O OpenFlow13 dump-flows {switch.name}'
                result = subprocess.check_output(cmd, shell=True).decode()
                flow_count = result.count('cookie')
                stats[switch.name]['flow_entries'] = flow_count
                info(f'    Flow entries: {flow_count}\n')
            except:
                info(f'    Could not get flow stats\n')
            
            # Port stats
            try:
                cmd = f'ovs-ofctl -O OpenFlow13 dump-ports {switch.name}'
                result = subprocess.check_output(cmd, shell=True).decode()
                
                # Parse port statistics
                total_rx = 0
                total_tx = 0
                total_drop = 0
                
                for line in result.split('\n'):
                    if 'rx pkts' in line.lower():
                        parts = line.split('pkts=')
                        if len(parts) > 1:
                            total_rx += int(parts[1].split(',')[0])
                    if 'tx pkts' in line.lower():
                        parts = line.split('pkts=')
                        if len(parts) > 1:
                            total_tx += int(parts[1].split(',')[0])
                    if 'drop=' in line.lower():
                        parts = line.split('drop=')
                        if len(parts) > 1:
                            total_drop += int(parts[1].split(',')[0])
                
                stats[switch.name]['rx_packets'] = total_rx
                stats[switch.name]['tx_packets'] = total_tx
                stats[switch.name]['dropped_packets'] = total_drop
                
                info(f'    RX packets: {total_rx}\n')
                info(f'    TX packets: {total_tx}\n')
                info(f'    Dropped: {total_drop}\n')
                
                if total_rx > 0:
                    drop_rate = (total_drop / total_rx) * 100
                    info(f'    Drop rate: {drop_rate:.2f}%\n')
                    stats[switch.name]['drop_rate'] = drop_rate
                    
            except Exception as e:
                info(f'    Could not get port stats: {str(e)}\n')
        
        # Save switch stats
        try:
            filename = f'switch_stats_SR{self.service_rate}.json'
            with open(filename, 'w') as f:
                json.dump(stats, f, indent=2)
            info(f'\n*** Switch statistics saved to {filename}\n')
        except:
            pass
        
        return stats

    def run_experiment(self, duration=500, arrival_rate=300):
        """Run complete experiment matching paper's methodology"""
        info('\n' + '='*70 + '\n')
        info('*** SDN QUEUEING MODEL VALIDATION EXPERIMENT ***\n')
        info('*** PARAMETERIZED FOR BOTH SR30 AND SR50 ***\n')
        info('='*70 + '\n')
        info(f'Duration: {duration}s\n')
        info(f'Arrival rate: {arrival_rate} kbps\n')
        info(f'Service rate: SR{self.service_rate} ({self.service_rate} packets/second)\n')
        info(f'Packet size: 1000 bits (125 bytes)\n')
        info(f'Traffic model: 2-phase MAP (Markovian Arrival Process)\n')
        info(f'Buffer size: 100 packets per switch\n')
        info(f'Inter-switch bandwidth: {self.service_rate} kbps ({self.service_rate} packets/second)\n')
        info(f'Host-switch bandwidth: 100 Mbps\n')
        info(f'QoS monitoring: ENABLED\n')
        info('='*70 + '\n')
        
        if not self.create_topology():
            info('\n*** Failed to create topology\n')
            return
        
        # Test connectivity
        self.test_connectivity()
        
        # Generate traffic
        self.generate_traffic(duration=duration, arrival_rate=arrival_rate)
        
        # Collect final stats
        self.collect_stats()
        
        info('\n*** Experiment complete!\n')
        info('*** Results saved to JSON files\n')
        info('*** Type "exit" to quit or continue with CLI\n\n')

    def cleanup(self):
        """Clean up network"""
        if self.net:
            info('\n*** Stopping network\n')
            self.net.stop()
        cleanup()


def main():
    """Main function"""
    setLogLevel('info')

    # Create topology with service rate parameter
    import sys
    
    # Check for service rate argument
    service_rate = 30  # Default
    if len(sys.argv) > 1:
        service_rate = int(sys.argv[1])
    
    topo = SDNTopology(controller_ip='127.0.0.1', controller_port=6653, service_rate=service_rate)

    # ===== OPTION 1: Run automated experiment (recommended) =====
    # Uncomment one of these to run specific experiment:
    
    # topo.run_experiment(duration=100, arrival_rate=300)   # Quick test (100s)
    # topo.run_experiment(duration=500, arrival_rate=300)   # Full test (as per paper)
    # topo.run_experiment(duration=500, arrival_rate=500)   # High load test

    # ===== OPTION 2: Manual control with CLI =====
    if topo.create_topology():
        topo.test_connectivity()

        info('\n*** Network is ready!\n')
        info('*** Available commands:\n')
        info('    pingall  - Test connectivity\n')
        info('    h1 ping h8 -c 10  - Ping from h1 to h8\n')
        info('    py topo.generate_traffic(duration=100, arrival_rate=300)  - Generate traffic\n')
        info('    py topo.collect_stats()  - Collect statistics\n')
        info('    exit - Quit\n\n')

        import mininet.cli
        mininet.cli.topo = topo
        CLI(topo.net)
        
    topo.cleanup()


if __name__ == '__main__':
    main()