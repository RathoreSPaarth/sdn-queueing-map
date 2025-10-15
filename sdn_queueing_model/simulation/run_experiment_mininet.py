#!/usr/bin/env python3
"""
Complete Mininet Experiment matching paper's methodology
Runs traffic generation + OVS monitoring simultaneously

UPDATED: Now supports both SR30 and SR50 service rates
"""

import sys
sys.path.insert(0, '.')
from network_topology import SDNTopology
from ovs_monitor import OVSMonitor
import time
import json
import threading

class MinetExperiment:
    def __init__(self, arrival_rate_kbps=300, duration=500, service_rate=30):
        """
        Initialize experiment
        
        Args:
            arrival_rate_kbps: Traffic arrival rate (100-1300 kbps)
            duration: Experiment duration in seconds
            service_rate: Service rate (30 or 50 packets/sec)
        """
        self.arrival_rate = arrival_rate_kbps
        self.duration = duration
        self.service_rate = service_rate
        self.results = {}
        
    def run(self):
        """
        Run complete experiment with monitoring
        """
        print("\n" + "="*70)
        print(f"MININET EXPERIMENT - SR{self.service_rate}")
        print("="*70)
        print(f"  Arrival Rate: {self.arrival_rate} kbps")
        print(f"  Duration: {self.duration}s")
        print(f"  Service Rate: SR{self.service_rate} ({self.service_rate} pkt/s)")
        print(f"  Link Capacity: {self.service_rate} kbps")
        print(f"  Utilization: {(self.arrival_rate/self.service_rate)*100:.0f}%")
        print("="*70 + "\n")
        
        # Create topology with specified service rate
        topo = SDNTopology(
            controller_ip='127.0.0.1',
            controller_port=6653,
            service_rate=self.service_rate  # Pass service rate!
        )
        
        if not topo.create_topology():
            print("❌ Failed to create topology!")
            return None
        
        # Wait for controller
        print("⏳ Waiting for controller connection...")
        time.sleep(5)
        
        # Test connectivity
        print("\n📡 Testing connectivity...")
        topo.test_connectivity()
        
        # Create monitors for all switches
        monitors = {
            's1': OVSMonitor('s1'),
            's2': OVSMonitor('s2'),
            's3': OVSMonitor('s3')
        }
        
        print(f"\n🚀 Starting experiment...")
        print(f"   Duration: {self.duration}s")
        print(f"   Monitoring interval: 1s")
        print(f"   Arrival rate: {self.arrival_rate} kbps")
        print(f"   Service rate: SR{self.service_rate}\n")
        
        # Start monitoring in separate threads
        monitor_threads = []
        monitor_results = {}
        
        def monitor_switch(switch_name, monitor):
            metrics = monitor.monitor_continuous(
                duration=self.duration,
                interval=1
            )
            monitor_results[switch_name] = metrics
        
        # Start monitoring threads
        for switch_name, monitor in monitors.items():
            thread = threading.Thread(
                target=monitor_switch,
                args=(switch_name, monitor)
            )
            thread.start()
            monitor_threads.append(thread)
        
        # Small delay to let monitors start
        time.sleep(2)
        
        # Generate traffic
        print(f"\n🌐 Generating traffic at {self.arrival_rate} kbps...")
        topo.generate_traffic(
            duration=self.duration - 10,  # Stop slightly early
            arrival_rate=self.arrival_rate
        )
        
        # Wait for monitoring to complete
        print("\n⏳ Waiting for monitoring to complete...")
        for thread in monitor_threads:
            thread.join()
        
        # Collect results
        print("\n📊 Processing results...")
        self.results = {
            'experiment_params': {
                'arrival_rate_kbps': self.arrival_rate,
                'duration': self.duration,
                'service_rate': self.service_rate
            },
            'switch_metrics': monitor_results
        }
        
        # Print results
        self._print_results()
        
        # Save results
        filename = f'mininet_results_{self.arrival_rate}kbps_SR{self.service_rate}.json'
        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n✓ Results saved to {filename}")
        
        # Cleanup
        topo.cleanup()
        
        return self.results
    
    def _print_results(self):
        """
        Print experiment results
        """
        print("\n" + "="*70)
        print(f"EXPERIMENT RESULTS - SR{self.service_rate}")
        print("="*70)
        
        for switch_name, metrics in self.results['switch_metrics'].items():
            if metrics:
                print(f"\n{switch_name.upper()}:")
                print(f"  Queue Length:    {metrics['avg_queue_length']:.2f} packets")
                print(f"  Throughput:      {metrics['throughput']:.2f} pkt/s")
                print(f"  Blocking Prob:   {metrics['blocking_prob']:.4f} ({metrics['blocking_prob']*100:.2f}%)")
                print(f"  Avg Delay:       {metrics['avg_delay']:.4f} s")
                print(f"  Packets:         {metrics['total_packets']} total, {metrics['total_drops']} dropped")
        
        print("\n" + "="*70)

def run_paper_experiments(service_rates=None):
    """
    Run all experiments from the paper
    
    Args:
        service_rates: List of service rates to test (default: [30, 50])
    """
    print("\n" + "="*70)
    print("RUNNING PAPER-STYLE EXPERIMENTS")
    print("Paper: Figures 18-25")
    print("="*70)
    
    # Arrival rates from paper (all 7 points)
    arrival_rates = [100, 300, 500, 700, 900, 1100, 1300]
    
    # Service rates from paper
    if service_rates is None:
        service_rates = [30, 50]
    
    # Full duration
    FULL_DURATION = 300 
    
    all_results = {}
    
    for sr in service_rates:
        all_results[f'SR{sr}'] = []
        
        print(f"\n{'='*70}")
        print(f"SERVICE RATE: SR{sr} ({sr} packets/sec = {sr} kbps)")
        print(f"{'='*70}")
        
        for rate_kbps in arrival_rates:
            print(f"\n--- Running: {rate_kbps} kbps @ SR{sr} ---")
            print(f"    Utilization: {(rate_kbps/sr)*100:.0f}%")
            
            exp = MinetExperiment(
                arrival_rate_kbps=rate_kbps,
                duration=FULL_DURATION, 
                service_rate=sr
            )
            
            result = exp.run()
            
            if result:
                all_results[f'SR{sr}'].append(result)
            
            # Small break between experiments
            print("\n⏸️  Pausing 30s before next experiment...")
            time.sleep(30)
    
    # Save all results
    filename = 'all_mininet_experiments.json'
    with open(filename, 'w') as f:
        json.dump(all_results, f, indent=2)
    
    print("\n" + "="*70)
    print("ALL EXPERIMENTS COMPLETE!")
    print(f"Results saved to: {filename}")
    print("="*70)
    
    # Print summary comparison
    print_comparison_summary(all_results)

def print_comparison_summary(all_results):
    """
    Print comparison summary between SR30 and SR50
    """
    print("\n" + "="*70)
    print("COMPARISON: SR30 vs SR50")
    print("="*70)
    print(f"{'Arrival Rate':<15} {'SR30 Blocking':<20} {'SR50 Blocking':<20} {'Improvement'}")
    print("-"*70)
    
    if 'SR30' in all_results and 'SR50' in all_results:
        for i in range(min(len(all_results['SR30']), len(all_results['SR50']))):
            sr30_data = all_results['SR30'][i]
            sr50_data = all_results['SR50'][i]
            
            rate = sr30_data['experiment_params']['arrival_rate_kbps']
            
            # Get blocking probability from s2 (central switch)
            sr30_blocking = sr30_data['switch_metrics'].get('s2', {}).get('blocking_prob', 0)
            sr50_blocking = sr50_data['switch_metrics'].get('s2', {}).get('blocking_prob', 0)
            
            improvement = ((sr30_blocking - sr50_blocking) / sr30_blocking * 100) if sr30_blocking > 0 else 0
            
            print(f"{rate} kbps{'':<8} {sr30_blocking*100:>6.2f}%{'':<13} {sr50_blocking*100:>6.2f}%{'':<13} {improvement:>5.1f}%")
    
    print("="*70)

def main():
    """
    Main function - run single experiment or full suite
    """
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == 'full':
            # Run all paper experiments
            if len(sys.argv) > 2:
                # Run for specific service rate only
                sr = int(sys.argv[2])
                print(f"\n🎯 Running full experiment suite for SR{sr} only")
                run_paper_experiments(service_rates=[sr])
            else:
                # Run for both SR30 and SR50
                print(f"\n🎯 Running full experiment suite for SR30 and SR50")
                run_paper_experiments()
        else:
            # Run single experiment
            rate = int(sys.argv[1])
            sr = int(sys.argv[2]) if len(sys.argv) > 2 else 30
            duration = int(sys.argv[3]) if len(sys.argv) > 3 else 300 
            
            exp = MinetExperiment(
                arrival_rate_kbps=rate,
                duration=duration,
                service_rate=sr
            )
            exp.run()
    else:
        print("\n" + "="*70)
        print("MININET EXPERIMENT RUNNER")
        print("="*70)
        print("\nUsage:")
        print("\n1. Single experiment:")
        print("   sudo python3 run_experiment_mininet.py <arrival_rate> [service_rate] [duration]")
        print("\n   Examples:")
        print("   sudo python3 run_experiment_mininet.py 300 30 300    # 300 kbps @ SR30 for 300s")
        print("   sudo python3 run_experiment_mininet.py 700 50 300    # 700 kbps @ SR50 for 300s")
        print("   sudo python3 run_experiment_mininet.py 300           # 300 kbps @ SR30 (default)")
        print("\n2. Full experiment suite:")
        print("   sudo python3 run_experiment_mininet.py full [service_rate]")
        print("\n   Examples:")
        print("   sudo python3 run_experiment_mininet.py full          # Run all 7 rates for SR30 AND SR50")
        print("   sudo python3 run_experiment_mininet.py full 30       # Run all 7 rates for SR30 only")
        print("   sudo python3 run_experiment_mininet.py full 50       # Run all 7 rates for SR50 only")
        print("\n   Full suite runs: [100, 300, 500, 700, 900, 1100, 1300] kbps")
        print("   Duration: 300s per experiment")
        print("   Total time: ~35 minutes per service rate")
        print("\n" + "="*70)

if __name__ == '__main__':
    main()