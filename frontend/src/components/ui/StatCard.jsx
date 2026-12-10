import React from 'react';
import { useCountUp } from '../../hooks/useCountUp';

/**
 * Indicador compacto. `value` numérico se anima al cambiar; `share` (0-1) dibuja una barra
 * con la proporción respecto del total.
 */
export default function StatCard({ icon, label, value, color, delay, share, hint, texto }) {
  const numeric = typeof value === 'number';
  const animated = useCountUp(numeric ? value : 0);
  return (
    <div className="glass stat-card animate-in" style={{ animationDelay: delay, '--stat-color': color }}>
      <div className="stat-card-icon">{React.cloneElement(icon, { size: 22 })}</div>
      <div className="stat-card-body">
        <div className="stat-card-label">{label}</div>
        <div className="stat-card-value tabular-nums">
          {numeric ? animated.toLocaleString('es-BO') : texto || <span className="stat-card-empty">—</span>}
        </div>
        {share != null && (
          <div className="stat-card-bar" aria-hidden="true">
            <span style={{ width: `${Math.round(share * 100)}%` }} />
          </div>
        )}
        {hint && <div className="stat-card-hint">{hint}</div>}
      </div>
    </div>
  );
}
