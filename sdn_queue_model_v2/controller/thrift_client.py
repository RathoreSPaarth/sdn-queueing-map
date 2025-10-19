"""
Thrift client for P4 switch communication
Uses simple_switch_CLI for table operations
"""

import subprocess
import time


class ThriftClient:
    """Client for managing P4 switch via runtime_CLI"""
    
    def __init__(self, thrift_ip='localhost', thrift_port=9090):
        self.thrift_ip = thrift_ip
        self.thrift_port = thrift_port
        
    def connect(self):
        """Test connection to switch"""
        try:
            # Test if switch is responding
            result = self._run_cli_command("show_tables")
            if result and 'ingress_table' in result:
                print(f"Connected to switch at port {self.thrift_port}")
                return True
            return False
        except Exception as e:
            print(f"Failed to connect to switch at port {self.thrift_port}: {e}")
            return False
    
    def disconnect(self):
        """No persistent connection in CLI mode"""
        pass
    
    def _run_cli_command(self, command, timeout=5):
        """
        Execute command via simple_switch_CLI
        
        Args:
            command: CLI command string
            timeout: Command timeout in seconds
            
        Returns:
            Command output as string
        """
        try:
            proc = subprocess.Popen(
                ['simple_switch_CLI', '--thrift-port', str(self.thrift_port)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = proc.communicate(input=command + '\n', timeout=timeout)
            return stdout
            
        except subprocess.TimeoutExpired:
            proc.kill()
            print(f"CLI command timed out: {command}")
            return None
        except Exception as e:
            print(f"CLI command failed: {e}")
            return None
    
    def table_add(self, table_name, action_name, match_keys, action_params=None):
        """
        Add entry to flow table
        
        Args:
            table_name: Name of table (e.g., 'MyIngress.ingress_table_1')
            action_name: Action to execute (e.g., 'MyIngress.i1_forward_to_port')
            match_keys: List of match field values (MAC addresses, IPs)
            action_params: List of action parameter values (port numbers)
            
        Returns:
            Entry handle (extracted from output) or None
        """
        if action_params is None:
            action_params = []
        
        # Build CLI command
        # Format: table_add <table_name> <action_name> <match_fields> => <action_params>
        match_str = ' '.join(str(k) for k in match_keys)
        action_str = ' '.join(str(p) for p in action_params)
        
        cmd = f"table_add {table_name} {action_name} {match_str}"
        if action_str:
            cmd += f" => {action_str}"
        
        print(f"CLI: {cmd}")
        
        result = self._run_cli_command(cmd)
        
        if result:
            # Try to extract entry handle
            for line in result.split('\n'):
                if 'Adding entry to' in line or 'entry handle' in line:
                    # Look for number in the line
                    parts = line.split()
                    for part in parts:
                        if part.isdigit():
                            return int(part)
            # If no handle found, return dummy value
            return 1
        
        return None
    
    def table_delete(self, table_name, entry_handle):
        """Delete entry from table"""
        cmd = f"table_delete {table_name} {entry_handle}"
        result = self._run_cli_command(cmd)
        return result is not None
    
    def table_clear(self, table_name):
        """Clear all entries from table"""
        cmd = f"table_clear {table_name}"
        result = self._run_cli_command(cmd)
        return result is not None
    
    def show_tables(self):
        """Show all tables"""
        return self._run_cli_command("show_tables")
    
    def table_dump(self, table_name):
        """Dump table entries"""
        return self._run_cli_command(f"table_dump {table_name}")


# Test if CLI is available
if __name__ == '__main__':
    print("Testing ThriftClient...")
    client = ThriftClient('localhost', 9092)
    if client.connect():
        print("Connection successful!")
        print("\nTables:")
        print(client.show_tables())
    else:
        print("Connection failed!")