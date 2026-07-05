"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTheme } from "@/components/ThemeProvider";
import {
  apiFetch,
  forgetMemory,
  listMemoryData,
  type GraphResponse,
  type MemoryDataItem,
} from "@/lib/api";
import {
  getDisplayedNodeIdsForDataId,
  resolveDataIds,
  toMindMapGraph,
  type ForceGraphLink,
  type ForceGraphNode,
} from "@/lib/graph";

const ForceGraph2D = dynamic(() => import("react-force-graph-2d"), { ssr: false });

const GRAPH_HEIGHT = 480;

type MindMapProps = {
  refreshKey?: number;
};

type NodeWithPosition = ForceGraphNode & { x?: number; y?: number };

type SelectionBounds = {
  boxX: number;
  boxY: number;
  boxW: number;
  boxH: number;
};

type DeleteOverlay = {
  x: number;
  y: number;
  dataId: string;
};

type ForceGraphHandle = {
  graph2ScreenCoords: (x: number, y: number) => { x: number; y: number };
};

function TrashIcon({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2m2 0v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V7h12Z"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M10 11v6M14 11v6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

function measureNodeVisualBounds(
  node: NodeWithPosition,
  ctx: CanvasRenderingContext2D,
  globalScale: number,
) {
  if (node.x === undefined || node.y === undefined) {
    return null;
  }

  const fontSize = Math.max(12 / globalScale, 3);
  const radius = node.nodeType === "Entity" ? 7 : 5;
  const pad = 10 / globalScale;

  ctx.font = `${fontSize}px sans-serif`;
  const labelWidth = ctx.measureText(node.name).width;
  const boxW = Math.max(labelWidth, radius * 2) + pad * 2;
  const boxH = radius * 2 + fontSize + pad * 2;
  const boxX = node.x - boxW / 2;
  const boxY = node.y - radius - pad;

  return {
    minX: boxX,
    minY: boxY,
    maxX: boxX + boxW,
    maxY: boxY + boxH,
  };
}

function measureGroupSelectionBounds(
  nodes: NodeWithPosition[],
  ctx: CanvasRenderingContext2D,
  globalScale: number,
): SelectionBounds | null {
  let minX = Number.POSITIVE_INFINITY;
  let minY = Number.POSITIVE_INFINITY;
  let maxX = Number.NEGATIVE_INFINITY;
  let maxY = Number.NEGATIVE_INFINITY;
  let found = false;

  for (const node of nodes) {
    const bounds = measureNodeVisualBounds(node, ctx, globalScale);
    if (!bounds) {
      continue;
    }

    found = true;
    minX = Math.min(minX, bounds.minX);
    minY = Math.min(minY, bounds.minY);
    maxX = Math.max(maxX, bounds.maxX);
    maxY = Math.max(maxY, bounds.maxY);
  }

  if (!found) {
    return null;
  }

  return {
    boxX: minX,
    boxY: minY,
    boxW: maxX - minX,
    boxH: maxY - minY,
  };
}

function drawSelectionBox(
  ctx: CanvasRenderingContext2D,
  bounds: SelectionBounds,
  globalScale: number,
) {
  const radius = 6 / globalScale;
  ctx.save();
  ctx.strokeStyle = "#dc2626";
  ctx.lineWidth = Math.max(1.5 / globalScale, 0.75);
  ctx.setLineDash([5 / globalScale, 4 / globalScale]);
  ctx.beginPath();
  ctx.roundRect(bounds.boxX, bounds.boxY, bounds.boxW, bounds.boxH, radius);
  ctx.stroke();
  ctx.restore();
}

export function MindMap({ refreshKey = 0 }: MindMapProps) {
  const { theme } = useTheme();
  const containerRef = useRef<HTMLDivElement>(null);
  const graphRef = useRef<ForceGraphHandle | null>(null);
  const selectionBoundsRef = useRef<SelectionBounds | null>(null);
  const overlayKeyRef = useRef("");
  const [size, setSize] = useState({ width: 0, height: GRAPH_HEIGHT });
  const [rawGraph, setRawGraph] = useState<GraphResponse>({ nodes: [], edges: [] });
  const [graph, setGraph] = useState<{ nodes: ForceGraphNode[]; links: ForceGraphLink[] }>({
    nodes: [],
    links: [],
  });
  const [memoryItems, setMemoryItems] = useState<MemoryDataItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<ForceGraphNode | null>(null);
  const [deleteOverlay, setDeleteOverlay] = useState<DeleteOverlay | null>(null);
  const [forgettingId, setForgettingId] = useState<string | null>(null);
  const [forgetError, setForgetError] = useState<string | null>(null);
  const [manualRefresh, setManualRefresh] = useState(0);

  useEffect(() => {
    let cancelled = false;

    async function fetchGraph() {
      setLoading(true);
      setError(null);
      setSelected(null);
      setDeleteOverlay(null);
      setForgetError(null);
      try {
        const [graphData, dataItems] = await Promise.all([
          apiFetch<GraphResponse>("/memory/graph"),
          listMemoryData(),
        ]);
        if (!cancelled) {
          setRawGraph(graphData);
          setGraph(toMindMapGraph(graphData));
          setMemoryItems(dataItems);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load mind map");
          setRawGraph({ nodes: [], edges: [] });
          setGraph({ nodes: [], links: [] });
          setMemoryItems([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    fetchGraph();

    return () => {
      cancelled = true;
    };
  }, [refreshKey, manualRefresh]);

  const selectedDataIds = useMemo(() => {
    if (!selected) {
      return [];
    }
    return resolveDataIds(selected.id, rawGraph);
  }, [rawGraph, selected]);

  const selectedDataId = selectedDataIds[0] ?? null;

  const highlightedNodeIds = useMemo(() => {
    if (!selectedDataId) {
      return new Set<string>();
    }

    return getDisplayedNodeIdsForDataId(
      selectedDataId,
      rawGraph,
      graph.nodes.map((node) => node.id),
    );
  }, [graph.nodes, rawGraph, selectedDataId]);

  const memoryById = useMemo(
    () => new Map(memoryItems.map((item) => [item.id, item])),
    [memoryItems],
  );

  const handleForget = useCallback(
    async (dataId: string) => {
      const label = memoryById.get(dataId)?.name ?? "this memory";
      const confirmed = window.confirm(
        `Forget "${label}"? This removes the entire source memory and all graph nodes extracted from it.`,
      );
      if (!confirmed) {
        return;
      }

      setForgettingId(dataId);
      setForgetError(null);
      try {
        await forgetMemory(dataId);
        setSelected(null);
        setDeleteOverlay(null);
        setManualRefresh((value) => value + 1);
      } catch (err) {
        setForgetError(err instanceof Error ? err.message : "Failed to forget memory");
      } finally {
        setForgettingId(null);
      }
    },
    [memoryById],
  );

  const updateDeleteOverlay = useCallback(() => {
    const bounds = selectionBoundsRef.current;
    const graphHandle = graphRef.current;

    if (!selectedDataId || !bounds || !graphHandle || highlightedNodeIds.size === 0) {
      overlayKeyRef.current = "";
      setDeleteOverlay(null);
      return;
    }

    const coords = graphHandle.graph2ScreenCoords(bounds.boxX + bounds.boxW, bounds.boxY);
    const key = `${Math.round(coords.x)}:${Math.round(coords.y)}:${selectedDataId}`;
    if (key === overlayKeyRef.current) {
      return;
    }

    overlayKeyRef.current = key;
    setDeleteOverlay({ x: coords.x, y: coords.y, dataId: selectedDataId });
  }, [highlightedNodeIds.size, selectedDataId]);

  const drawMemorySelection = useCallback(
    (ctx: CanvasRenderingContext2D, globalScale: number) => {
      if (!selectedDataId || highlightedNodeIds.size === 0) {
        selectionBoundsRef.current = null;
        return;
      }

      const highlightedNodes = graph.nodes.filter((node) =>
        highlightedNodeIds.has(node.id),
      ) as NodeWithPosition[];

      const bounds = measureGroupSelectionBounds(highlightedNodes, ctx, globalScale);
      selectionBoundsRef.current = bounds;

      if (bounds) {
        drawSelectionBox(ctx, bounds, globalScale);
      }
    },
    [graph.nodes, highlightedNodeIds, selectedDataId],
  );

  const measureContainer = useCallback(() => {
    const element = containerRef.current;
    if (!element) {
      return;
    }

    const width = element.clientWidth;
    const height = element.clientHeight;

    if (width > 0 && height > 0) {
      setSize({ width, height });
    }
  }, []);

  useLayoutEffect(() => {
    measureContainer();
  }, [measureContainer, graph.nodes.length, loading]);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) {
      return;
    }

    const observer = new ResizeObserver(() => {
      measureContainer();
    });

    observer.observe(element);
    return () => observer.disconnect();
  }, [measureContainer, graph.nodes.length, loading]);

  useEffect(() => {
    selectionBoundsRef.current = null;
    overlayKeyRef.current = "";
    setDeleteOverlay(null);
  }, [selected, selectedDataId]);

  const isDark = theme === "dark";
  const colors = {
    background: isDark ? "#0a0908" : "#f2f4f3",
    node: "#49111c",
    nodeOther: isDark ? "#5e503f" : "#a9927d",
    link: isDark ? "#a9927d88" : "#5e503f66",
    linkLabel: isDark ? "#a9927d" : "#5e503f",
    text: isDark ? "#f2f4f3" : "#0a0908",
  };

  return (
    <div className="rounded-2xl border border-border bg-surface p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-medium text-foreground">Mind map</h2>
          <p className="mt-1 text-sm text-muted">
            Click a node to select it — use the delete icon to forget its source memory.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setManualRefresh((value) => value + 1)}
          className="rounded-lg border border-border px-3 py-1.5 text-xs text-muted transition hover:border-sand hover:text-foreground"
        >
          Refresh
        </button>
      </div>

      {loading && (
        <div className="flex h-[360px] items-center justify-center text-sm text-muted">
          Loading graph…
        </div>
      )}

      {error && (
        <p className="mb-4 rounded-lg border border-wine/40 bg-wine/20 px-3 py-2 text-sm text-foreground">
          {error}
        </p>
      )}

      {!loading && !error && graph.nodes.length === 0 && (
        <div className="flex h-[360px] items-center justify-center text-sm text-muted">
          No graph data yet. Save a memory above to build your mind map.
        </div>
      )}

      {!loading && graph.nodes.length > 0 && (
        <div
          ref={containerRef}
          className="relative w-full overflow-hidden rounded-xl border border-border"
          style={{ height: GRAPH_HEIGHT }}
        >
          {forgetError && (
            <p className="absolute inset-x-3 top-3 z-20 rounded-lg border border-wine/40 bg-wine/20 px-3 py-2 text-sm text-foreground">
              {forgetError}
            </p>
          )}

          {deleteOverlay && (
            <button
              type="button"
              title="Forget source memory"
              disabled={forgettingId !== null}
              onClick={(event) => {
                event.stopPropagation();
                void handleForget(deleteOverlay.dataId);
              }}
              className="absolute z-20 flex h-7 w-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-red-500 bg-surface text-red-600 shadow-sm transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60 dark:hover:bg-red-950/40"
              style={{ left: deleteOverlay.x, top: deleteOverlay.y }}
            >
              {forgettingId === deleteOverlay.dataId ? (
                <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-red-500 border-t-transparent" />
              ) : (
                <TrashIcon />
              )}
            </button>
          )}

          {size.width > 0 && (
            <ForceGraph2D
              ref={graphRef as never}
              width={size.width}
              height={size.height}
              graphData={graph}
              backgroundColor={colors.background}
              nodeLabel={(node) => {
                const n = node as ForceGraphNode;
                return n.description ? `${n.name}\n\n${n.description}` : n.name;
              }}
              linkLabel={(link) => (link as ForceGraphLink).name}
              linkColor={() => colors.link}
              linkDirectionalArrowLength={4}
              linkDirectionalArrowRelPos={1}
              linkCurvature={0.15}
              linkWidth={1.5}
              nodeRelSize={7}
              nodeCanvasObjectMode={() => "replace"}
              nodeColor={(node) =>
                (node as ForceGraphNode).nodeType === "Entity" ? colors.node : colors.nodeOther
              }
              nodeCanvasObject={(node, ctx, globalScale) => {
                const n = node as NodeWithPosition;
                const label = n.name;
                const fontSize = Math.max(12 / globalScale, 3);
                const radius = n.nodeType === "Entity" ? 7 : 5;

                if (n.x === undefined || n.y === undefined) {
                  return;
                }

                ctx.beginPath();
                ctx.arc(n.x, n.y, radius, 0, 2 * Math.PI);
                ctx.fillStyle = n.nodeType === "Entity" ? colors.node : colors.nodeOther;
                ctx.fill();

                ctx.font = `${fontSize}px sans-serif`;
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.fillStyle = colors.text;
                ctx.fillText(label, n.x, n.y + radius + fontSize);
              }}
              onNodeClick={(node) => {
                setForgetError(null);
                setSelected(node as ForceGraphNode);
              }}
              onBackgroundClick={() => {
                setSelected(null);
                setForgetError(null);
              }}
              onRenderFramePost={(ctx, globalScale) => {
                drawMemorySelection(ctx, globalScale);
                updateDeleteOverlay();
              }}
              cooldownTicks={80}
              onEngineStop={updateDeleteOverlay}
            />
          )}
        </div>
      )}

      {!loading && graph.nodes.length > 0 && (
        <p className="mt-3 text-xs text-muted">
          {graph.nodes.length} nodes · {graph.links.length} relationships
        </p>
      )}
    </div>
  );
}
