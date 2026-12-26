import React, { useEffect, useState } from 'react';
import { Bell, LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest, formatDateTime } from '../lib/api';
import { NotificationItem } from '../types';
import { BrandMark, SampleDataNotice, UserAvatar } from './ui';

export interface NavItem {
  id: string;
  label: string;
  icon: React.ReactNode;
  badge?: number;
}

export type PortalTheme = 'patient' | 'doctor' | 'caregiver' | 'admin';

interface PortalShellProps {
  portalTitle: string;
  portalTheme?: PortalTheme;
  navItems: NavItem[];
  activeId: string;
  onSelect: (id: string) => void;
  children: React.ReactNode;
  extraClassName?: string;
  sidebarNote?: React.ReactNode;
  sidebarFooterLabel?: string;
  headerExtra?: React.ReactNode;
  headerActions?: React.ReactNode;
}

export const PortalShell: React.FC<PortalShellProps> = ({
  portalTitle,
  portalTheme = 'patient',
  navItems,
  activeId,
  onSelect,
  children,
  extraClassName = '',
  sidebarNote,
  sidebarFooterLabel,
  headerExtra,
  headerActions,
}) => {
  const { user, logout } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const isDarkSidebar = portalTheme === 'doctor' || portalTheme === 'admin';

  const loadNotifications = async () => {
    try {
      const list = await apiRequest<NotificationItem[]>('/notifications');
      setNotifications(list);
    } catch {
      // silent
    }
  };

  useEffect(() => {
    loadNotifications();
  }, [activeId]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const markAllRead = async () => {
    try {
      await apiRequest('/notifications/read-all', { method: 'POST' });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // silent
    }
  };

  const sidebarSurface = isDarkSidebar
    ? 'bg-dark-forest text-white border-r border-dark-forest-deep'
    : portalTheme === 'caregiver'
    ? 'bg-[#F2EDE3] text-charcoal border-r border-warm-border'
    : 'bg-[#EEF5F2] text-charcoal border-r border-[#D6E6DF]';

  const brandSub = isDarkSidebar ? 'text-light-mint/75' : 'text-muted-grey';
  const dividerCls = isDarkSidebar ? 'border-white/[0.12]' : portalTheme === 'caregiver' ? 'border-warm-border' : 'border-[#D6E6DF]';

  const navContent = (
    <div className="flex flex-col h-full">
      <div className={`px-5 py-5 border-b ${dividerCls} flex items-center gap-3`}>
        <BrandMark size={38} variant={isDarkSidebar ? 'inverted' : 'default'} />
        <div className="min-w-0">
          <div className={`font-display text-base font-bold leading-tight tracking-tight truncate ${isDarkSidebar ? 'text-white' : 'text-charcoal'}`}>
            Denture 360
          </div>
          <div className={`text-xs truncate ${brandSub}`}>{portalTitle}</div>
        </div>
      </div>

      <nav aria-label={`${portalTitle} navigation`} className="flex-1 overflow-y-auto px-3 py-3 space-y-0.5">
        {navItems.map((item) => {
          const active = item.id === activeId;
          const activeCls = isDarkSidebar
            ? 'bg-white/[0.14] text-white font-semibold shadow-sm'
            : portalTheme === 'caregiver'
            ? 'bg-deep-teal text-white font-semibold shadow-sm'
            : 'bg-white text-deep-teal font-semibold border border-mint-border shadow-sm';
          const idleCls = isDarkSidebar
            ? 'text-white/80 hover:bg-white/[0.08] hover:text-white'
            : 'text-charcoal/80 hover:bg-white/[0.65] hover:text-charcoal';
          const badgeCls = isDarkSidebar
            ? active
              ? 'bg-light-mint text-dark-forest'
              : 'bg-emerald text-white'
            : active && portalTheme === 'caregiver'
            ? 'bg-light-mint text-deep-teal'
            : 'bg-deep-teal text-white';

          const compactNav = navItems.length > 10;
          const veryCompactNav = navItems.length > 13;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelect(item.id);
                setDrawerOpen(false);
              }}
              aria-current={active ? 'page' : undefined}
              className={`w-full flex items-center justify-between gap-2.5 px-3.5 ${
                veryCompactNav ? 'py-1.5 text-[13px]' : compactNav ? 'py-2 text-sm' : 'py-2.5 text-sm'
              } rounded-xl transition-all duration-150 ${
                active ? activeCls : idleCls
              }`}
            >
              <span className="flex items-center gap-3 min-w-0">
                <span className={`shrink-0 ${active ? '' : isDarkSidebar ? 'text-light-mint/75' : 'text-deep-teal/80'}`}>
                  {item.icon}
                </span>
                <span className="truncate">{item.label}</span>
              </span>
              {typeof item.badge === 'number' && item.badge > 0 && (
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold tabular-nums ${badgeCls}`}>
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {sidebarNote && <div className="px-3 pb-3">{sidebarNote}</div>}

      <div className={`p-4 border-t ${dividerCls}`}>
        <div
          className={`flex items-center gap-3 p-2.5 rounded-xl mb-3 ${
            isDarkSidebar ? 'bg-white/[0.08] border border-white/10' : 'bg-white border border-warm-border'
          }`}
        >
          <UserAvatar
            name={user?.full_name}
            size="sm"
            tone={isDarkSidebar ? 'mint' : portalTheme === 'caregiver' ? 'cream' : 'teal'}
          />
          <div className="min-w-0 flex-1">
            <p className={`text-sm font-semibold truncate leading-tight ${isDarkSidebar ? 'text-white' : 'text-charcoal'}`}>
              {user?.full_name}
            </p>
            <p className={`text-[11px] truncate mt-0.5 capitalize ${isDarkSidebar ? 'text-light-mint/75' : 'text-muted-grey'}`}>
              {sidebarFooterLabel || `${user?.role} account`}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={logout}
          className={`w-full inline-flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-sm font-semibold transition ${
            isDarkSidebar
              ? 'border border-white/[0.18] bg-white/5 text-white hover:bg-white/[0.14]'
              : 'border border-warm-border bg-white text-charcoal hover:bg-soft-cream'
          }`}
        >
          <LogOut className="w-4 h-4" aria-hidden="true" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className={`min-h-screen flex bg-warm-ivory text-charcoal ${extraClassName}`}>
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside className={`hidden lg:flex w-[264px] shrink-0 sticky top-0 h-screen flex-col ${sidebarSurface}`}>
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-dark-forest/[0.45] backdrop-blur-[1px]"
            onClick={() => setDrawerOpen(false)}
            aria-hidden="true"
          />
          <aside className={`relative z-10 w-[280px] max-w-[85vw] h-full shadow-elevated flex flex-col ${sidebarSurface}`}>
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              aria-label="Close navigation menu"
              className={`absolute top-4 right-3.5 p-1.5 rounded-lg ${
                isDarkSidebar ? 'text-white/80 hover:bg-white/10' : 'text-muted-grey hover:bg-white'
              }`}
            >
              <X className="w-5 h-5" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 min-h-[68px] px-4 sm:px-6 lg:px-8 py-2.5 border-b border-warm-border bg-warm-ivory/95 backdrop-blur-sm flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-2 rounded-xl border border-warm-border bg-white text-charcoal hover:bg-soft-cream shrink-0"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="lg:hidden inline-flex items-center gap-2 font-display font-bold text-charcoal text-sm shrink-0">
                Denture 360
              </span>
              <span className="hidden lg:inline text-sm font-semibold text-charcoal truncate">
                {portalTitle}
              </span>
              {user?.is_sample_data && <SampleDataNotice />}
            </div>
            {headerExtra && <div className="hidden md:flex items-center flex-1 max-w-md ml-2">{headerExtra}</div>}
          </div>

          <div className="relative flex items-center gap-2.5 shrink-0">
            {headerActions && <div className="hidden sm:flex items-center gap-2">{headerActions}</div>}
            <button
              type="button"
              onClick={() => {
                setNotifOpen((o) => !o);
                if (!notifOpen) loadNotifications();
              }}
              aria-label={`Notifications (${unreadCount} unread)`}
              aria-expanded={notifOpen}
              className="relative inline-flex items-center justify-center w-10 h-10 rounded-xl border border-warm-border bg-white text-charcoal hover:bg-soft-cream transition"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-deep-teal text-white text-[10px] font-bold flex items-center justify-center tabular-nums ring-2 ring-warm-ivory">
                  {unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-12 w-[min(25rem,calc(100vw-2rem))] max-h-[440px] overflow-y-auto rounded-2xl border border-warm-border bg-white shadow-elevated z-40">
                <div className="px-4 py-3.5 border-b border-warm-border bg-soft-cream/60 flex items-center justify-between sticky top-0">
                  <span className="font-display text-sm font-bold text-charcoal">Notifications</span>
                  <div className="flex items-center gap-2.5">
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={markAllRead}
                        className="text-xs font-semibold text-deep-teal hover:underline"
                      >
                        Mark all read
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      aria-label="Close notifications"
                      className="p-1 rounded-lg text-muted-grey hover:bg-white hover:text-charcoal"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                <div className="divide-y divide-[#F0ECE3]">
                  {notifications.length === 0 ? (
                    <p className="p-6 text-sm text-muted-grey text-center">You are all caught up.</p>
                  ) : (
                    notifications.slice(0, 14).map((n) => (
                      <div key={n.id} className={`p-4 text-sm transition-colors ${n.is_read ? 'bg-white' : 'bg-light-mint/[0.45]'}`}>
                        <div className="flex items-start justify-between gap-2">
                          <p className="font-semibold text-charcoal text-xs leading-snug">{n.title}</p>
                          {n.is_simulated && (
                            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-[#FBF3E4] border border-[#EBD8B4] text-[#7D5210] shrink-0">
                              SIM
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-muted-grey leading-relaxed">{n.body}</p>
                        <p className="mt-1.5 text-[11px] text-subtle-grey tabular-nums">
                          {formatDateTime(n.created_at)}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto d360-view-enter"
        >
          {children}
        </main>
      </div>
    </div>
  );
};
