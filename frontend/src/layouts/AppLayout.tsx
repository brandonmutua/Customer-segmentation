import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import type { NavItem } from '../navigation'
import { NAV_ITEMS, UNAVAILABLE_ITEMS } from '../navigation'

interface NavLinksProps {
  items: NavItem[]
  muted?: boolean
  onNavigate: () => void
}

function NavLinks({ items, muted = false, onNavigate }: NavLinksProps) {
  return (
    <div className="space-y-1">
      {items.map((item) => (
        <NavLink
          key={item.path}
          to={item.path}
          end={item.path === '/'}
          onClick={onNavigate}
          className={({ isActive }) =>
            `block rounded-md px-3 py-2 text-sm ${
              isActive
                ? 'bg-brand text-white'
                : muted
                  ? 'text-slate-500 hover:bg-white/10 hover:text-white'
                  : 'hover:bg-white/10 hover:text-white'
            }`
          }
        >
          {item.label}
        </NavLink>
      ))}
    </div>
  )
}

export default function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = () => setMenuOpen(false)

  return (
    <div className="min-h-screen bg-page font-sans text-slate-900">
      {menuOpen ? (
        <div className="fixed inset-0 z-30 bg-black/40 md:hidden" onClick={closeMenu} aria-hidden="true" />
      ) : null}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-sidebar text-slate-300 transition-transform md:translate-x-0 ${
          menuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-5 text-base font-semibold text-white">Customer Value Intelligence</div>
        <nav aria-label="Main" className="flex-1 space-y-6 overflow-y-auto px-3">
          <NavLinks items={NAV_ITEMS} onNavigate={closeMenu} />
          <div>
            <p className="px-3 pb-1 text-xs font-medium tracking-wide text-slate-500 uppercase">Not available yet</p>
            <NavLinks items={UNAVAILABLE_ITEMS} muted onNavigate={closeMenu} />
          </div>
        </nav>
        <p className="px-5 py-4 text-xs text-slate-400">
          Olist marketplace data (BRL). Lifetime value uses a separate dataset.
        </p>
      </aside>

      <div className="md:pl-64">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            className="rounded-md border border-slate-300 px-2.5 py-1 text-sm"
          >
            Menu
          </button>
          <span className="text-sm font-semibold">Customer Value Intelligence</span>
        </header>
        <main className="mx-auto max-w-6xl p-4 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
