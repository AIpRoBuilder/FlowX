"""Graph class for loading and managing graph structure from JSON."""

# Modified 2026-12-07: modernize annotations and preserve exception causes.
import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from flowx_core.tools.file_tools import collect_session_state_keys_from_node_file
from flowx_core.tools.workflow_node_reference import canonical_meta_node_kind


@dataclass
class NodeMeta:
    """Metadata wrapper for a graph node."""
    
    name: str
    type: str
    desc: str
    meta_node_kind: str = ""
    ext_data: dict[str, Any] | str | None = None
    inputs_format: dict[str, str] = field(default_factory=dict)
    enable: bool = True
    depends: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, node: Mapping[str, Any]) -> "NodeMeta":
        """Build a normalized ``NodeMeta`` from raw graph JSON data."""
        raw_inputs_format = node.get('inputs_format', {})
        inputs_format: dict[str, str] = {}
        if isinstance(raw_inputs_format, Mapping):
            for key, value in raw_inputs_format.items():
                field_name = str(key).strip()
                field_type = str(value).strip()
                if field_name and field_type:
                    inputs_format[field_name] = field_type

        depends = node.get('depends', [])
        ext_data = node.get('ext_data')
        meta_node_kind = canonical_meta_node_kind(
            meta_node_kind=str(node.get('meta_node_kind') or node.get('metaNodeKind') or '').strip() or None,
            ext_data=ext_data,
        )

        return cls(
            name=str(node.get('name', '')),
            type=str(node.get('type', '')),
            desc=str(node.get('desc', '')),
            meta_node_kind=meta_node_kind,
            ext_data=ext_data,
            inputs_format=inputs_format,
            enable=bool(node.get('enable', True)),
            depends=list(depends) if isinstance(depends, list) else [],
        )
    
    def to_dict(self) -> dict[str, Any]:
        """Convert node metadata to dictionary."""
        return asdict(self)


class Graph:
    """Graph class that loads and manages graph structure from JSON."""
    
    def __init__(self, graph_json_path: str):
        """Initialize graph by loading from JSON file.
        
        Args:
            graph_json_path: Path to the graph JSON file.
            
        Raises:
            FileNotFoundError: If graph JSON file not found.
            json.JSONDecodeError: If JSON file is invalid.
        """
        self.graph_json_path = Path(graph_json_path)
        self.nodes: list[dict[str, Any]] = []
        self.node_metas: dict[str, NodeMeta] = {}
        self._load_graph()
    
    def _load_graph(self) -> None:
        """Load graph from JSON file and parse nodes."""
        if not self.graph_json_path.exists():
            raise FileNotFoundError(f"Graph JSON file not found: {self.graph_json_path}")
        
        try:
            with open(self.graph_json_path, encoding='utf-8') as f:
                graph_data = json.load(f)
        except json.JSONDecodeError as e:
            raise json.JSONDecodeError(f"Invalid JSON in {self.graph_json_path}: {e.msg}", e.doc, e.pos) from e
        
        # Extract nodes
        if 'nodes' not in graph_data:
            raise ValueError("Graph JSON must contain 'nodes' key")
        
        self.nodes = graph_data.get('nodes', [])
        self._build_node_metas()
    
    def _build_node_metas(self) -> None:
        """Build node metadata objects from nodes data."""
        self.node_metas.clear()
        
        for node in self.nodes:
            try:
                node_meta = NodeMeta.from_dict(node)
                self.node_metas[node_meta.name] = node_meta
            except Exception as e:
                raise ValueError(f"Failed to create NodeMeta from node {node}: {e}") from e
    
    def get_node_meta(self, node_name: str) -> NodeMeta | None:
        """Get metadata for a specific node.
        
        Args:
            node_name: Name of the node.
            
        Returns:
            NodeMeta object if node exists, None otherwise.
        """
        return self.node_metas.get(node_name)
    
    def get_node_metas_as_dict(self) -> dict[str, dict[str, Any]]:
        """Get all node metadata as dictionary format.
        
        Returns:
            Dictionary where keys are node names and values are node attribute dicts.
        """
        return {name: meta.to_dict() for name, meta in self.node_metas.items()}
    
    def get_node_dependencies(self, node_name: str) -> list[str]:
        """Get dependencies for a specific node.
        
        Args:
            node_name: Name of the node.
            
        Returns:
            List of node names that this node depends on.
        """
        meta = self.get_node_meta(node_name)
        return meta.depends if meta else []
    
    def get_graph_size(self) -> int:
        """Get total number of nodes in the graph.
        
        Returns:
            Number of nodes.
        """
        return len(self.node_metas)

    def _collect_ancestors(self, node_name: str) -> set[str]:
        """Collect all ancestor nodes (including itself) by following dependencies.

        Args:
            node_name: Target node name.

        Returns:
            Set of node names that can reach ``node_name`` via dependency edges.
        """
        if node_name not in self.node_metas:
            return set()

        ancestors: set[str] = set()
        stack: list[str] = [node_name]

        while stack:
            current = stack.pop()
            if current in ancestors:
                continue
            ancestors.add(current)

            for dep in self.get_node_dependencies(current):
                if dep in self.node_metas and dep not in ancestors:
                    stack.append(dep)

        return ancestors

    def get_ancestor_session_state_keys(self, node_name: str, include_current: bool = True) -> list[str]:
        """Get all ``session_state`` keys used by a node and its ancestors.

        This method uses ``_collect_ancestors`` to resolve relevant node names,
        loads corresponding node files from the graph JSON directory, and then
        extracts all string keys accessed on the ``session_state`` dict.

        Args:
            node_name: Target node name.
            include_current: Whether to include ``node_name`` itself when collecting
                keys. Defaults to ``True`` for backward compatibility.

        Returns:
            Sorted list of unique session_state keys from ancestor node files.
        """
        if node_name not in self.node_metas:
            return []

        ancestor_names = self._collect_ancestors(node_name)
        if not include_current:
            ancestor_names.discard(node_name)
        if not ancestor_names:
            return []

        node_dir = self.graph_json_path.resolve().parent
        all_keys: set[str] = set()

        for ancestor_name in ancestor_names:
            node_file = node_dir / f"{ancestor_name}.py"
            all_keys.update(collect_session_state_keys_from_node_file(str(node_file), ancestor_name))

        return sorted(all_keys)

    def is_weakly_connected(self) -> bool:
        """Check if the graph is weakly connected.
        
        A directed graph is weakly connected if the underlying undirected graph
        is connected, meaning there is a path between every pair of nodes when
        treating all edges as bidirectional.
        
        Returns:
            True if the graph is weakly connected, False otherwise.
        """
        if not self.node_metas:
            return True
        
        # Build adjacency list treating graph as undirected
        adj: dict[str, list[str]] = {name: [] for name in self.node_metas}
        
        for node_name, meta in self.node_metas.items():
            # Add edges from node to its dependencies
            for dep in meta.depends:
                if dep in adj:
                    adj[node_name].append(dep)
                    adj[dep].append(node_name)
        
        # DFS from first node to check if all nodes are reachable
        start_node = next(iter(self.node_metas))
        visited = set()
        stack = [start_node]
        
        while stack:
            node = stack.pop()
            if node in visited:
                continue
            visited.add(node)
            for neighbor in adj[node]:
                if neighbor not in visited:
                    stack.append(neighbor)
        
        # Graph is weakly connected if all nodes were visited
        return len(visited) == len(self.node_metas)
    
    def is_dag(self) -> tuple[bool, Iterable[str]]:
        """Check whether a graph JSON definition is a DAG.

        Returns a tuple of ``(is_acyclic, cycle_path)``. ``cycle_path`` will be an
        ordered iterable of node names describing one detected cycle when
        ``is_acyclic`` is False; otherwise it is empty.
        """

        nodes = self.get_node_metas_as_dict()

        # Include referenced-but-undefined nodes to trace cycles across dependencies.
        all_nodes: set[str] = set(nodes)
        for info in nodes.values():
            for dep in info.get("depends", []) or []:
                all_nodes.add(str(dep))

        visiting: set[str] = set()
        visited: set[str] = set()
        cycle: list[str] = []

        def dfs(node: str, stack: list[str]) -> bool:
            if node in visiting:
                # Capture the cycle path from the first occurrence of ``node``.
                idx = stack.index(node)
                cycle.extend(stack[idx:] + [node])
                return False

            if node in visited:
                return True

            visiting.add(node)
            next_stack = stack + [node]
            deps = nodes.get(node, {}).get("depends", []) or []
            for dep in deps:
                dep_name = str(dep)
                if not dfs(dep_name, next_stack):
                    return False

            visiting.remove(node)
            visited.add(node)
            return True

        for node_name in all_nodes:
            if node_name in visited:
                continue
            if not dfs(node_name, []):
                return False, cycle

        return True, []
    
    def get_topological_sorted_nodes(self) -> list[str]:
        """Get nodes in topological order using Kahn's algorithm.
        
        This performs a topological sort on the graph based on node dependencies.
        Nodes with no dependencies come first, followed by nodes whose dependencies
        have been satisfied.
        
        Returns:
            List of node names in topological order.
            
        Raises:
            ValueError: If the graph contains a cycle.
        """
        from collections import deque
        
        # Check if graph is a DAG
        is_acyclic, cycle_path = self.is_dag()
        if not is_acyclic:
            raise ValueError(f"Graph contains a cycle: {' -> '.join(cycle_path)}")
        
        # Build in-degree map and adjacency list
        in_degree: dict[str, int] = {name: 0 for name in self.node_metas}
        adj_list: dict[str, list[str]] = {name: [] for name in self.node_metas}
        
        # Calculate in-degrees and build adjacency list
        for node_name, meta in self.node_metas.items():
            for dep in meta.depends:
                if dep in self.node_metas:
                    adj_list[dep].append(node_name)
                    in_degree[node_name] += 1
        
        # Initialize queue with nodes that have no dependencies
        queue: deque = deque([name for name in self.node_metas if in_degree[name] == 0])
        sorted_nodes: list[str] = []
        
        # Process nodes in topological order
        while queue:
            node = queue.popleft()
            sorted_nodes.append(node)
            
            # Reduce in-degree for dependent nodes
            for dependent in adj_list[node]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)
        
        return sorted_nodes
    
    def __repr__(self) -> str:
        """String representation of the graph."""
        return (f"Graph(path={self.graph_json_path}, "
                f"nodes={self.get_graph_size()})")
