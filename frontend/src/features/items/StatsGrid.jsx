import { LayoutDashboard, Database, HardDrive } from 'lucide-react';
import StatCard from '../../components/ui/StatCard';

const pct = (n, total) => (total ? `${Math.round((n / total) * 100)}% del total` : null);

export default function StatsGrid({ statusFilter, hasSearched, stats }) {
  const total = hasSearched ? stats.total : null;
  const titulo = statusFilter === 'pendiente' ? 'Pendientes' : 'Procesados';
  return (
    <div className="stats-grid mb-10">
      <StatCard
        icon={<LayoutDashboard />}
        label={`Total ${titulo.toLowerCase()}`}
        value={total}
        color="var(--primary)"
        delay="0.1s"
        hint={hasSearched ? 'Según los filtros aplicados' : 'Pulsa Consultar para cargar'}
      />
      <StatCard
        icon={<Database />}
        label="Lista 1 · Gestión Baja"
        value={hasSearched ? stats.list1 : null}
        color="var(--serie-l1)"
        delay="0.18s"
        share={hasSearched && total ? stats.list1 / total : null}
        hint={hasSearched ? pct(stats.list1, total) : null}
      />
      <StatCard
        icon={<HardDrive />}
        label="Lista 2 · Migración Post a Pre"
        value={hasSearched ? stats.list2 : null}
        color="var(--serie-l2)"
        delay="0.26s"
        share={hasSearched && total ? stats.list2 / total : null}
        hint={hasSearched ? pct(stats.list2, total) : null}
      />
    </div>
  );
}
