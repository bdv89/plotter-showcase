import type { exportPool } from '../api/client';
import { useAppStore } from '../store/appStore';

// Everything that makes a session reopen identically: what Save writes into the .db and what
// Share freezes into a snapshot. One builder, so the two can never drift apart.
export function poolPayload(): Parameters<typeof exportPool>[0] {
  const {
    files, fileStyles, extractedColumns, plotStyle, drawings, processing,
    xColumn, yColumns, y2Columns,
    statsVisible, statsCols, statsHiddenExtracted, extractedDecimals, hiddenLegend,
    extractRecipes,
  } = useAppStore.getState();
  return {
    files, styles: fileStyles, extracted: extractedColumns,
    // Drawings AND the stats box ride inside plot_style (backend keeps it as
    // an opaque dict) — no backend change needed to persist either.
    plot_style: {
      ...plotStyle,
      drawings,
      stats: { visible: statsVisible, cols: statsCols, hiddenExtracted: statsHiddenExtracted, decimals: extractedDecimals },
      hiddenLegend,
      // Les recettes d'extraction : sans elles, un pool rechargé garde ses
      // colonnes mais ne sait plus les rejouer sur de nouveaux fichiers.
      recipes: extractRecipes,
    } as typeof plotStyle,
    processing,
    x_column: xColumn, y_columns: yColumns, y2_columns: y2Columns,
  };
}
