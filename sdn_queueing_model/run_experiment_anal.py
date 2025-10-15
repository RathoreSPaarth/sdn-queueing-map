#!/usr/bin/env python3
"""
Run experiments comparing analytical model with Mininet packet-based simulation
Matches the experimental setup from Section 6 of the paper
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import numpy as np
import matplotlib.pyplot as plt
import json
from analytical_model.dmap import DMAP
from analytical_model.phase_type import PhaseType
from analytical_model.matrices import TransitionMatrices
from analytical_model.solver import MatrixGeometricSolver
from analytical_model.metrics import PerformanceMetrics

class ExperimentRunner:
    def __init__(self):
        self.results = {
            'analytical': {},
            'mininet': {}
        }
    
    def _create_dmap(self, arrival_rate_kbps):
        """
        Create DMAP with varying arrival rates
        
        Args:
            arrival_rate_kbps: Arrival rate in kbps (100-1300)
        
        Returns:
            DMAP object with appropriate arrival rate
        """
        # Normalize arrival rate (100 kbps = baseline)
        # Scale the transition probabilities based on load
        lambda_base = 0.2  # Base arrival rate
        scale = arrival_rate_kbps / 500.0  # 500 kbps as reference point
        
        # Create DMAP where D1 entries increase with arrival rate
        # Keep matrix stochastic: D0 + D1 rows sum to 1
        p_arrival = min(0.4 * scale, 0.8)  # Cap at 0.8 to keep valid
        
        D0 = np.array([[0.5, 0.5 - p_arrival],
                       [0.5 - p_arrival, 0.5]])
        D1 = np.array([[p_arrival/2, p_arrival/2],
                       [p_arrival/2, p_arrival/2]])
        
        return DMAP(D0, D1)
    
    def _create_phase_type(self, service_rate, num_tables=3):
        """
        Create Phase-Type distribution matching paper's service rates
        
        Args:
            service_rate: Target packets per second (30 or 50)
            num_tables: Number of flow tables (default 3)
        
        Returns:
            PhaseType object with appropriate service rate
        """
        beta = np.zeros(num_tables)
        beta[0] = 1.0  # Start at first table
        
        # Create different Phase-Type matrices for SR30 and SR50
        # Adjust diagonal probabilities to control service rate
        # Higher diagonal = slower service (more time in each phase)
        
        if service_rate == 30:
            # SR30: Slower processing (higher diagonal values)
            S = np.array([[0.35, 0.20, 0.10],
                          [0.0, 0.40, 0.20],
                          [0.0, 0.0, 0.35]])
            S0 = np.array([0.15, 0.20, 0.30])  # Table miss
            S1 = np.array([0.20, 0.20, 0.35])  # Table hit
        elif service_rate == 50:
            # SR50: Faster processing (lower diagonal values)
            S = np.array([[0.25, 0.25, 0.15],
                          [0.0, 0.30, 0.25],
                          [0.0, 0.0, 0.20]])
            S0 = np.array([0.15, 0.20, 0.35])  # Table miss
            S1 = np.array([0.20, 0.25, 0.45])  # Table hit
        else:
            # Default: use original from paper
            S = np.array([[0.3, 0.2, 0.1],
                          [0.0, 0.4, 0.2],
                          [0.0, 0.0, 0.3]])
            S0 = np.array([0.2, 0.2, 0.3])
            S1 = np.array([0.2, 0.2, 0.4])
        
        ph = PhaseType(beta, S, S0, S1)
        
        # Verify the service rate achieved
        print(f"  Created Phase-Type: target={service_rate}, actual μ={ph.mu:.4f}")
        
        return ph
    
    def run_analytical_model(self, buffer_size=100, arrival_rate_kbps=300, 
                            service_rate=30):
        """
        Run analytical model matching paper's setup
        
        Args:
            buffer_size: Buffer size (n) 
            arrival_rate_kbps: Arrival rate in kbps (100-1300)
            service_rate: Service rate in packets/second (30 or 50)
        """
        print("\n" + "="*70)
        print("RUNNING ANALYTICAL MODEL")
        print("="*70)
        print(f"Buffer size: {buffer_size}")
        print(f"Arrival rate: {arrival_rate_kbps} kbps")
        print(f"Service rate: SR{service_rate} ({service_rate} pkt/s)")
        print("="*70)
        
        # Create DMAP with proper arrival rate
        dmap = self._create_dmap(arrival_rate_kbps)
        print(f"DMAP arrival rate λ: {dmap.lambda_rate:.4f}")
        
        # Create Phase-Type distributions with target service rate
        ph_ingress = self._create_phase_type(service_rate, num_tables=3)
        ph_egress = self._create_phase_type(service_rate, num_tables=3)
        
        print(f"Ingress service rate μ1: {ph_ingress.mu:.4f}")
        print(f"Egress service rate μ2: {ph_egress.mu:.4f}")
        
        # System parameters
        params = {
            'n': buffer_size,
            'alpha1': 0.3, 'alpha2': 0.4, 'alpha3': 0.3,
            'gamma1': 0.2, 'gamma2': 0.3, 'gamma3': 0.5,
            'omega1': 0.3, 'omega2': 0.7,
            'eta1': 0.2, 'eta2': 0.3, 'eta3': 0.5
        }
        
        # Build and solve
        matrices = TransitionMatrices(dmap, ph_ingress, ph_egress, params)
        solver = MatrixGeometricSolver(matrices)
        pi = solver.solve()
        
        # Calculate metrics
        metrics_calc = PerformanceMetrics(matrices, solver, dmap, ph_ingress, ph_egress)
        metrics = metrics_calc.get_all_metrics()
        
        print("\n✓ Analytical model complete")
        
        return metrics
    
    def run_mininet_experiment(self, buffer_size=100, arrival_rate_kbps=300, duration=500):
        """
        Instructions for running Mininet experiment
        
        This function provides instructions since Mininet needs to run with sudo
        """
        print("\n" + "="*70)
        print("MININET EXPERIMENT INSTRUCTIONS")
        print("="*70)
        print("\nTo run the Mininet experiment, follow these steps:\n")
        print("1. In Terminal 1, start the Ryu controller:")
        print("   $ ryu-manager ryu_controller.py --verbose\n")
        print("2. In Terminal 2, run the Mininet topology:")
        print(f"   $ sudo python improved_topology.py\n")
        print("3. Once in Mininet CLI, generate traffic:")
        print(f"   mininet> py topo.generate_traffic(duration={duration}, arrival_rate={arrival_rate_kbps})\n")
        print("4. Collect statistics from the controller output")
        print("5. Save the results and compare with analytical model")
        print("="*70)
        
        # Return placeholder - real results come from actual Mininet run
        return {
            'note': 'Run Mininet manually as described above',
            'buffer_size': buffer_size,
            'arrival_rate_kbps': arrival_rate_kbps,
            'duration': duration
        }
    
    def compare_results(self, analytical, mininet_file=None):
        """
        Compare analytical and Mininet results
        
        Args:
            analytical: Dict of analytical results
            mininet_file: Path to JSON file with Mininet results
        """
        print("\n" + "="*70)
        print("COMPARISON: ANALYTICAL vs MININET")
        print("="*70)
        
        print("\nAnalytical Model Results:")
        print(f"  Queue Length (L):      {analytical['L']:.4f}")
        print(f"  Delay:                 {analytical['delay']:.4f}")
        print(f"  Blocking Probability:  {analytical['P_blocking']:.6f}")
        print(f"  Throughput:            {analytical['throughput']:.4f}")
        print(f"  Utilization:           {analytical['utilization']:.4f}")
        
        if mininet_file and os.path.exists(mininet_file):
            with open(mininet_file, 'r') as f:
                mininet = json.load(f)
            
            print("\nMininet Simulation Results:")
            print(f"  Queue Length:          {mininet.get('avg_queue_length', 'N/A')}")
            print(f"  Delay:                 {mininet.get('avg_delay', 'N/A')}")
            print(f"  Blocking Probability:  {mininet.get('blocking_prob', 'N/A')}")
            print(f"  Throughput:            {mininet.get('throughput', 'N/A')}")
            print(f"  Utilization:           {mininet.get('utilization', 'N/A')}")
        else:
            print("\nMininet results not available yet.")
            print("Run the Mininet experiment and save results to compare.")
        
        print("="*70)
    
    def plot_comparison(self, arrival_rates_kbps=[100, 300, 500, 700, 900, 1100, 1300],
                       service_rates=[30, 50]):
        """
        Generate comparison plots matching paper's experiments
        Tests SR30 and SR50 across different arrival rates
        """
        print("\n" + "="*70)
        print("GENERATING COMPARISON PLOTS (Paper Style)")
        print("="*70)
        
        results = {'SR30': [], 'SR50': []}
        
        for sr in service_rates:
            print(f"\n--- Service Rate: SR{sr} ({sr} pkt/s) ---")
            
            for rate_kbps in arrival_rates_kbps:
                print(f"  Running: {rate_kbps} kbps...", end='\r')
                
                try:
                    metrics = self.run_analytical_model(
                        buffer_size=100,
                        arrival_rate_kbps=rate_kbps,
                        service_rate=sr
                    )
                    
                    results[f'SR{sr}'].append({
                        'arrival_rate': rate_kbps,
                        'queue_length': metrics['L'],
                        'delay': metrics['delay'],
                        'blocking_prob': metrics['P_blocking'],
                        'throughput': metrics['throughput'],
                        'lambda': metrics['lambda']
                    })
                except Exception as e:
                    print(f"\n  ERROR at {rate_kbps} kbps: {e}")
                    continue
            
            print(f"\n  ✓ SR{sr} complete")
        
        # Save results
        output_file = 'paper_style_results.json'
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\n✓ Results saved to {output_file}")
        
        # Plot results
        self._create_paper_plots(results)
        
        print("\n✓ Plots generated")
        print("="*70)
        
        return results
    
    def _create_paper_plots(self, results):
        """Create plots matching paper's Figure 18-25 style"""
        
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle('Performance: SR30 vs SR50 (Analytical Model)', 
                     fontsize=16, fontweight='bold')
        
        colors = {'SR30': '#1f77b4', 'SR50': '#2ca02c'}
        
        # Plot 1: Queue Length
        ax = axes[0, 0]
        for sr_name in ['SR30', 'SR50']:
            data = results[sr_name]
            arrival_rates = [d['arrival_rate'] for d in data]
            queue_lengths = [d['queue_length'] for d in data]
            ax.plot(arrival_rates, queue_lengths, 'o-', 
                   color=colors[sr_name], label=sr_name, 
                   linewidth=2, markersize=6)
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold')
        ax.set_ylabel('Average Queue Length', fontweight='bold')
        ax.set_title('Queue Length vs Arrival Rate')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # Plot 2: Delay
        ax = axes[0, 1]
        for sr_name in ['SR30', 'SR50']:
            data = results[sr_name]
            arrival_rates = [d['arrival_rate'] for d in data]
            delays = [d['delay'] for d in data]
            ax.plot(arrival_rates, delays, 'o-',
                   color=colors[sr_name], label=sr_name,
                   linewidth=2, markersize=6)
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold')
        ax.set_ylabel('Average Delay', fontweight='bold')
        ax.set_title('Delay vs Arrival Rate')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # Plot 3: Blocking Probability
        ax = axes[1, 0]
        for sr_name in ['SR30', 'SR50']:
            data = results[sr_name]
            arrival_rates = [d['arrival_rate'] for d in data]
            blocking = [d['blocking_prob'] for d in data]
            ax.plot(arrival_rates, blocking, 'o-',
                   color=colors[sr_name], label=sr_name,
                   linewidth=2, markersize=6)
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold')
        ax.set_ylabel('Blocking Probability', fontweight='bold')
        ax.set_title('Blocking Probability vs Arrival Rate')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # Plot 4: Throughput
        ax = axes[1, 1]
        for sr_name in ['SR30', 'SR50']:
            data = results[sr_name]
            arrival_rates = [d['arrival_rate'] for d in data]
            throughput = [d['throughput'] for d in data]
            ax.plot(arrival_rates, throughput, 'o-',
                   color=colors[sr_name], label=sr_name,
                   linewidth=2, markersize=6)
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold')
        ax.set_ylabel('Throughput', fontweight='bold')
        ax.set_title('Throughput vs Arrival Rate')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig('paper_style_comparison.png', dpi=300, bbox_inches='tight')
        print("  Plot saved: paper_style_comparison.png")

def main():
    """Main experiment runner"""
    print("\n" + "="*70)
    print("SDN SWITCH QUEUEING MODEL - PAPER-STYLE EXPERIMENTS")
    print("="*70)
    
    runner = ExperimentRunner()
    
    # Run experiments matching paper's setup
    print("\nGenerating results for SR30 and SR50 across arrival rates...")
    print("(This matches Figures 18-25 in the paper)")
    
    response = input("\nRun paper-style experiments? (y/n): ")
    if response.lower() == 'y':
        results = runner.plot_comparison()
        
        # Print summary
        print("\n" + "="*70)
        print("RESULTS SUMMARY")
        print("="*70)
        for sr in ['SR30', 'SR50']:
            print(f"\n{sr} Results:")
            data = results[sr]
            print(f"  Arrival rates tested: {[d['arrival_rate'] for d in data]}")
            print(f"  Queue length range: {min(d['queue_length'] for d in data):.2f} - {max(d['queue_length'] for d in data):.2f}")
            print(f"  Blocking prob range: {min(d['blocking_prob'] for d in data):.4f} - {max(d['blocking_prob'] for d in data):.4f}")
    
    print("\n" + "="*70)
    print("EXPERIMENT COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()