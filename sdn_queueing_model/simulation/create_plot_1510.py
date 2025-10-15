#!/usr/bin/env python3
"""
Generate Figures 18-25 from Mininet Experimental Data
Matches the paper's format exactly
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

class MinetPlotter:
    def __init__(self):
        """Initialize plotter"""
        self.data = None
        
    def load_data(self, filename='all_mininet_experiments.json'):
        """Load Mininet experimental results"""
        try:
            with open(filename, 'r') as f:
                self.data = json.load(f)
            print(f"✓ Loaded data from {filename}")
            return True
        except FileNotFoundError:
            print(f"❌ File not found: {filename}")
            print("   Run: sudo python3 run_experiment_mininet.py full")
            return False
    
    def extract_metrics(self, service_rate='SR30'):
        """
        Extract metrics from experimental data for plotting
        
        Returns dict with lists of metrics for each arrival rate
        """
        if not self.data or service_rate not in self.data:
            return None
        
        experiments = self.data[service_rate]
        
        metrics = {
            'arrival_rates': [],
            'queue_lengths': [],
            'delays': [],
            'blocking_probs': [],
            'throughputs': [],
            'total_packets': [],
            'total_drops': [],
            'packets_to_controller': []  # Estimated
        }
        
        for exp in experiments:
            params = exp['experiment_params']
            switches = exp['switch_metrics']
            
            # Aggregate across all switches (s1, s2, s3)
            valid_switches = [s for s in switches.values() if s is not None]
            
            if not valid_switches:
                continue
            
            # Average metrics across switches
            avg_queue = np.mean([s['avg_queue_length'] for s in valid_switches])
            avg_delay = np.mean([s['avg_delay'] for s in valid_switches])
            avg_blocking = np.mean([s['blocking_prob'] for s in valid_switches])
            avg_throughput = np.mean([s['throughput'] for s in valid_switches])
            
            # Total metrics across switches
            total_pkts = sum(s['total_packets'] for s in valid_switches)
            total_drops = sum(s['total_drops'] for s in valid_switches)
            
            # Estimate packets to controller (approximation)
            # Assume 50% of dropped packets went to controller
            est_controller = int(total_drops * 0.5)
            
            # Store metrics
            metrics['arrival_rates'].append(params['arrival_rate_kbps'])
            metrics['queue_lengths'].append(avg_queue)
            metrics['delays'].append(avg_delay * 1000)  # Convert to milliseconds
            metrics['blocking_probs'].append(avg_blocking)  # Keep as fraction (0.0 to 1.0)
            metrics['throughputs'].append(avg_throughput)
            metrics['total_packets'].append(total_pkts)
            metrics['total_drops'].append(total_drops)
            metrics['packets_to_controller'].append(est_controller)
        
        return metrics
    
    def create_all_figures(self):
        """Generate all 8 figures (18-25)"""
        
        # Extract data for both service rates
        sr30 = self.extract_metrics('SR30')
        sr50 = self.extract_metrics('SR50')
        
        if not sr30:
            print("❌ No data for SR30")
            return
        
        # Create figure with 4x2 grid
        fig = plt.figure(figsize=(18, 16))
        gs = GridSpec(4, 2, figure=fig, hspace=0.35, wspace=0.25)
        
        fig.suptitle('SDN Switch Performance Analysis from Mininet Experiments\n' + 
                     'Figures 18-25: Experimental Validation', 
                     fontsize=16, fontweight='bold', y=0.995)
        
        # Define colors
        colors = {'SR30': '#1f77b4', 'SR50': '#ff7f0e'}
        
        # Create each subplot
        ax1 = fig.add_subplot(gs[0, 0])
        ax2 = fig.add_subplot(gs[0, 1])
        ax3 = fig.add_subplot(gs[1, 0])
        ax4 = fig.add_subplot(gs[1, 1])
        ax5 = fig.add_subplot(gs[2, 0])
        ax6 = fig.add_subplot(gs[2, 1])
        ax7 = fig.add_subplot(gs[3, 0])
        ax8 = fig.add_subplot(gs[3, 1])
        
        # Plot each figure
        self._plot_figure_18(ax1, sr30, sr50, colors)
        self._plot_figure_19(ax2, sr30, sr50, colors)
        self._plot_figure_20(ax3, sr30, sr50, colors)
        self._plot_figure_21(ax4, sr30, sr50, colors)
        self._plot_figure_22(ax5, sr30, sr50, colors)
        self._plot_figure_23(ax6, sr30, sr50, colors)
        self._plot_figure_24(ax7, sr30, sr50, colors)
        self._plot_figure_25(ax8, sr30, sr50, colors)
        
        plt.savefig('figures_18_25_mininet.png', dpi=300, bbox_inches='tight')
        print("\n✓ All figures saved: figures_18_25_mininet.png")
        
        return fig
    
    def _plot_figure_18(self, ax, sr30, sr50, colors):
        """Figure 18: Average Queue Length vs Arrival Rate (AUTO-SCALED)"""
        ax.plot(sr30['arrival_rates'], sr30['queue_lengths'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['queue_lengths'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        # AUTO-SCALE: Remove forced zoom - let matplotlib decide
        ax.axhline(y=100, color='red', linestyle='--', 
                  alpha=0.5, linewidth=1.5, label='Buffer Limit (100)')
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Average Queue Length (packets)', fontweight='bold', fontsize=12)
        ax.set_title('Figure 18: Queue Length vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
    
    def _plot_figure_19(self, ax, sr30, sr50, colors):
        """Figure 19: Average Delay vs Arrival Rate"""
        ax.plot(sr30['arrival_rates'], sr30['delays'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['delays'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Average Delay (ms)', fontweight='bold', fontsize=12)
        ax.set_title('Figure 19: Delay vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_ylim(bottom=0)
    
    def _plot_figure_20(self, ax, sr30, sr50, colors):
        """Figure 20: Blocking Probability vs Arrival Rate"""
        ax.plot(sr30['arrival_rates'], sr30['blocking_probs'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['blocking_probs'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        # AUTO-SCALE: Remove forced zoom - let matplotlib decide
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Blocking Probability', fontweight='bold', fontsize=12)
        ax.set_title('Figure 20: Blocking Probability vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
    
    def _plot_figure_21(self, ax, sr30, sr50, colors):
        """Figure 21: Number of Packets Dropped vs Arrival Rate"""
        ax.plot(sr30['arrival_rates'], sr30['total_drops'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['total_drops'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Packets Dropped', fontweight='bold', fontsize=12)
        ax.set_title('Figure 21: Packet Drops vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.ticklabel_format(style='scientific', axis='y', scilimits=(0,0))
    
    def _plot_figure_22(self, ax, sr30, sr50, colors):
        """Figure 22: Fraction of Packets to Controller"""
        # Calculate fraction
        sr30_frac = [c / (p if p > 0 else 1) for c, p in 
                     zip(sr30['packets_to_controller'], sr30['total_packets'])]
        
        ax.plot(sr30['arrival_rates'], sr30_frac, 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            sr50_frac = [c / (p if p > 0 else 1) for c, p in 
                        zip(sr50['packets_to_controller'], sr50['total_packets'])]
            ax.plot(sr50['arrival_rates'], sr50_frac, 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Fraction to Controller', fontweight='bold', fontsize=12)
        ax.set_title('Figure 22: Packets to Controller (Fraction)', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_ylim(bottom=0)
    
    def _plot_figure_23(self, ax, sr30, sr50, colors):
        """Figure 23: Number of Packets to Controller"""
        ax.plot(sr30['arrival_rates'], sr30['packets_to_controller'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['packets_to_controller'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Packets to Controller', fontweight='bold', fontsize=12)
        ax.set_title('Figure 23: Packets to Controller (Absolute)', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.ticklabel_format(style='scientific', axis='y', scilimits=(0,0))
    
    def _plot_figure_24(self, ax, sr30, sr50, colors):
        """Figure 24: Successful Packet Transmissions"""
        # Successful = Total - Dropped
        sr30_success = [p - d for p, d in 
                       zip(sr30['total_packets'], sr30['total_drops'])]
        
        ax.plot(sr30['arrival_rates'], sr30_success, 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            sr50_success = [p - d for p, d in 
                           zip(sr50['total_packets'], sr50['total_drops'])]
            ax.plot(sr50['arrival_rates'], sr50_success, 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Successful Transmissions', fontweight='bold', fontsize=12)
        ax.set_title('Figure 24: Successful Transmissions vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.ticklabel_format(style='scientific', axis='y', scilimits=(0,0))
    
    def _plot_figure_25(self, ax, sr30, sr50, colors):
        """Figure 25: Throughput vs Arrival Rate"""
        ax.plot(sr30['arrival_rates'], sr30['throughputs'], 
               'o-', color=colors['SR30'], label='SR30', 
               linewidth=2.5, markersize=8)
        
        if sr50:
            ax.plot(sr50['arrival_rates'], sr50['throughputs'], 
                   's-', color=colors['SR50'], label='SR50', 
                   linewidth=2.5, markersize=8)
        
        ax.set_xlabel('Arrival Rate (kbps)', fontweight='bold', fontsize=12)
        ax.set_ylabel('Throughput (packets/sec)', fontweight='bold', fontsize=12)
        ax.set_title('Figure 25: Throughput vs Arrival Rate', 
                    fontweight='bold', fontsize=13)
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_ylim(bottom=0)
    
    def print_summary(self):
        """Print summary statistics"""
        sr30 = self.extract_metrics('SR30')
        sr50 = self.extract_metrics('SR50')
        
        print("\n" + "="*70)
        print("EXPERIMENTAL RESULTS SUMMARY")
        print("="*70)
        
        if sr30:
            print("\nSR30 (30 packets/sec):")
            print(f"  Arrival rates tested: {sr30['arrival_rates']}")
            print(f"  Blocking probability range: {min(sr30['blocking_probs']):.4f} - {max(sr30['blocking_probs']):.4f}")
            print(f"  Throughput range: {min(sr30['throughputs']):.2f} - {max(sr30['throughputs']):.2f} pkt/s")
            print(f"  Total packets dropped: {sum(sr30['total_drops'])}")
        
        if sr50:
            print("\nSR50 (50 packets/sec):")
            print(f"  Arrival rates tested: {sr50['arrival_rates']}")
            print(f"  Blocking probability range: {min(sr50['blocking_probs']):.4f} - {max(sr50['blocking_probs']):.4f}")
            print(f"  Throughput range: {min(sr50['throughputs']):.2f} - {max(sr50['throughputs']):.2f} pkt/s")
            print(f"  Total packets dropped: {sum(sr50['total_drops'])}")
        
        print("="*70)

def main():
    """Main function"""
    print("\n" + "="*70)
    print("GENERATING FIGURES 18-25 FROM MININET DATA")
    print("="*70)
    
    plotter = MinetPlotter()
    
    # Load data
    if not plotter.load_data('all_mininet_experiments.json'):
        return
    
    # Create plots
    print("\n📊 Creating figures...")
    plotter.create_all_figures()
    
    # Print summary
    plotter.print_summary()
    
    print("\n✓ Done! Check 'figures_18_25_mininet.png'")
    print("="*70)

if __name__ == '__main__':
    main()