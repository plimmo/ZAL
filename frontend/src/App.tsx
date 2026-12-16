import { Component, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ErrorInfo, FormEvent, ReactNode } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  CalendarDays,
  Check,
  ChevronRight,
  CircleHelp,
  Clock3,
  Dumbbell,
  FileText,
  House,
  LogOut,
  Moon,
  Menu,
  MessageCircle,
  Paperclip,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Star,
  Sun,
  Target,
  TicketPercent,
  Trophy,
  UserRound,
  UsersRound,
  Wallet,
  X,
} from "lucide-react";
import {
  apiUrl,
  downloadAttachment,
  getToken,
  jsonBody,
  request,
  setToken,
  upload,
} from "./api";
import type {
  AdminUser,
  Competition,
  Conversation,
  Direction,
  Goal,
  GymClass,
  Membership,
  Notification,
  Profile,
  Promotion,
  Review,
  SupportMessage,
  Trainer,
  User,
} from "./types";

class ErrorBoundary extends Component<
  { children: ReactNode; fallback?: ReactNode },
  { error: Error | null }
> {
  state = { error: null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Render error:", error, info);
  }
  render() {
    if (this.state.error) {
      return (
        this.props.fallback ?? (
          <div className="empty-state">
            <span className="empty-icon"><CircleHelp size={22} /></span>
            <strong>Не удалось загрузить страницу</strong>
            <p>{(this.state.error as Error).message}</p>
            <button
              className="button button-outline"
              onClick={() => this.setState({ error: null })}
            >
              Попробовать снова
            </button>
          </div>
        )
      );
    }
    return this.props.children;
  }
}

type Section =
  | "home"
  | "schedule"
  | "memberships"
  | "directions"
  | "trainers"
  | "promotions"
  | "reviews"
  | "events"
  | "goals"
  | "support"
  | "notifications"
  | "profile"
  | "admin";

const VALID_SECTIONS: Section[] = [
  "home",
  "schedule",
  "memberships",
  "directions",
  "trainers",
  "promotions",
  "reviews",
  "events",
  "goals",
  "support",
  "notifications",
  "profile",
  "admin",
];

const PRIVATE_SECTIONS: Section[] = [
  "goals",
  "support",
  "notifications",
  "profile",
  "admin",
];

function getSectionFromHash(): Section {
  const hash = window.location.hash.replace(/^#\/?/, "") as Section;
  return VALID_SECTIONS.includes(hash) ? hash : "home";
}

type Toast = { text: string; tone: "success" | "error" };
type AuthMode = "login" | "register" | "recovery" | "2fa";

const navigation: { id: Section; label: string; icon: typeof House }[] = [
  { id: "home", label: "Обзор", icon: House },
  { id: "schedule", label: "Расписание", icon: CalendarDays },
  { id: "memberships", label: "Абонементы", icon: TicketPercent },
  { id: "directions", label: "Направления", icon: Dumbbell },
  { id: "trainers", label: "Тренеры", icon: UsersRound },
  { id: "promotions", label: "Акции", icon: Star },
  { id: "reviews", label: "Отзывы", icon: MessageCircle },
  { id: "events", label: "События", icon: Trophy },
  { id: "goals", label: "Мои цели", icon: Target },
  { id: "support", label: "Поддержка", icon: MessageCircle },
];

const dateFormatter = new Intl.DateTimeFormat("ru-RU", {
  day: "numeric",
  month: "long",
});
const dateTimeFormatter = new Intl.DateTimeFormat("ru-RU", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

function formatPrice(value: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(value);
}

function formatDate(value: string): string {
  return dateFormatter.format(new Date(value));
}

function formatDateTime(value: string): string {
  return dateTimeFormatter.format(new Date(value));
}

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : "Что-то пошло не так";
}

function useRemote<T>(path: string, active = true) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(active);
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    if (!active) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setData(await request<T>(path));
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setLoading(false);
    }
  }, [active, path]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, loading, error, reload, setData };
}

function App() {
  const [section, setSection] = useState<Section>(getSectionFromHash);
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(() => Boolean(getToken()));
  const [authOpen, setAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState<AuthMode>("login");
  const [toast, setToast] = useState<Toast | null>(null);
  const [search, setSearch] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    return (localStorage.getItem("zal_theme") as "dark" | "light") ?? "dark";
  });

  useEffect(() => {
    document.body.classList.toggle("light", theme === "light");
    localStorage.setItem("zal_theme", theme);
  }, [theme]);

  function toggleTheme() {
    setTheme((t) => (t === "dark" ? "light" : "dark"));
  }

  const [installPrompt, setInstallPrompt] = useState<{
    prompt: () => Promise<void>;
    userChoice: Promise<{ outcome: string }>;
  } | null>(null);
  const toastTimer = useRef<number | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);

  const notify = useCallback((text: string, tone: Toast["tone"] = "success") => {
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    setToast({ text, tone });
    toastTimer.current = window.setTimeout(() => setToast(null), 4200);
  }, []);

  useEffect(() => () => {
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
  }, []);

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchInput.current?.focus();
      } else if (event.key === "Escape" && searchInput.current === document.activeElement) {
        setSearch("");
        searchInput.current?.blur();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, []);

useEffect(() => {
    let cancelled = false;
    async function restoreSession() {
      if (!getToken()) {
        setAuthLoading(false);
        return;
      }
      try {
        const current = await request<User>("/auth/me");
        if (!cancelled) setUser(current);
      } catch {
        if (!cancelled) setToken(null);
      } finally {
        if (!cancelled) setAuthLoading(false);
      }
    }
    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      setSection(getSectionFromHash());
      setMenuOpen(false);
      setSearch("");
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    const handleInstall = (event: Event) => {
      event.preventDefault();
      const promptEvent = event as Event & {
        prompt: () => Promise<void>;
        userChoice: Promise<{ outcome: string }>;
      };
      setInstallPrompt(promptEvent);
    };
    window.addEventListener("beforeinstallprompt", handleInstall);
    return () => window.removeEventListener("beforeinstallprompt", handleInstall);
  }, []);

  useEffect(() => {
    if (!user) {
      setUnread(0);
      return;
    }
    let mounted = true;
    const refresh = async () => {
      try {
        const notifications = await request<Notification[]>("/users/me/notifications");
        if (mounted) setUnread(notifications.filter((item) => !item.is_read).length);
      } catch {
        if (mounted) setUnread(0);
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => {
      mounted = false;
      window.clearInterval(timer);
    };
  }, [user, section]);

  const isAdmin = user?.role === "admin";

  async function handleLogin(nextUser: User, token: string) {
    setToken(token);
    setUser(nextUser);
    setAuthOpen(false);
    notify(`С возвращением, ${nextUser.first_name}!`);
  }

function signOut() {
    setToken(null);
    setUser(null);
    setSection("home");
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);
    notify("Вы вышли из аккаунта");
  }

  function changeSection(next: Section) {
    setSection(next);
    setMenuOpen(false);
    setSearch("");
    const nextHash = `#${next}`;
    if (window.location.hash !== nextHash) {
      window.location.hash = nextHash;
    }
  }

const page = useMemo(() => {
    if (authLoading && PRIVATE_SECTIONS.includes(section)) {
      return <LoadingLine />;
    }
    const props = { user, notify, openAuth: () => setAuthOpen(true), search };
    switch (section) {
      case "home":
        return <HomePage {...props} onNavigate={changeSection} />;
      case "schedule":
        return <SchedulePage {...props} />;
      case "memberships":
        return <MembershipsPage {...props} />;
      case "directions":
      case "trainers":
      case "promotions":
      case "events":
        return <CatalogPage section={section} {...props} />;
      case "reviews":
        return <ReviewsPage {...props} />;
      case "goals":
        return <GoalsPage {...props} />;
      case "support":
        return <SupportPage {...props} />;
      case "notifications":
        return <NotificationsPage {...props} onChanged={() => setUnread(0)} />;
      case "profile":
        return <ProfilePage {...props} />;
      case "admin":
        return <AdminPage {...props} onNavigate={changeSection} />;
    }
}, [authLoading, section, user, notify, search]);

  const visibleNavigation = navigation.filter((item) => {
    if (item.id === "goals" || item.id === "support") return Boolean(user);
    return true;
  });

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <button className="brand" onClick={() => changeSection("home")} aria-label="На главную">
          <span className="brand-mark"><Dumbbell size={18} strokeWidth={2} /></span>
          <span className="brand-word">ZAL<span>.</span></span>
        </button>
        <div className="club-label">ТРЕНАЖЁРНЫЙ ЗАЛ · ОМСК</div>
        <nav className="side-nav" aria-label="Основная навигация">
          <span className="nav-caption">МЕНЮ</span>
          {visibleNavigation.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-link ${section === id ? "active" : ""}`}
              key={id}
              onClick={() => changeSection(id)}
            >
              <Icon size={18} strokeWidth={1.8} />
              <span>{label}</span>
              {id === "support" && unread > 0 && <span className="nav-badge">{unread}</span>}
            </button>
          ))}
          {isAdmin && (
            <>
              <span className="nav-caption nav-caption-admin">УПРАВЛЕНИЕ</span>
              <button
                className={`nav-link ${section === "admin" ? "active" : ""}`}
                onClick={() => changeSection("admin")}
              >
                <ShieldCheck size={18} strokeWidth={1.8} />
                <span>Панель администратора</span>
              </button>
            </>
          )}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <span className="sidebar-note-icon"><Dumbbell size={17} /></span>
            <div><strong>Твоя сила — в движении</strong><small>Увидимся на тренировке</small></div>
          </div>
          {user ? (
            <button className="sidebar-profile" onClick={() => changeSection("profile")}>
              <span className="avatar">{user.first_name?.[0] ?? ""}{user.last_name?.[0] ?? ""}</span>
              <span className="sidebar-user-copy">
                <strong>{user.first_name} {user.last_name}</strong>
                <small>{isAdmin ? "Администратор" : "Участник клуба"}</small>
              </span>
              <ChevronRight size={16} />
            </button>
          ) : (
            <button className="sidebar-signin" onClick={() => setAuthOpen(true)}>
              Войти в аккаунт <ArrowRight size={16} />
            </button>
          )}
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <button className="mobile-menu icon-button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Открыть меню">
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="breadcrumb">ZAL <ChevronRight size={14} /> <span>{navigation.find((item) => item.id === section)?.label ?? (section === "admin" ? "Панель" : section === "profile" ? "Профиль" : "Уведомления")}</span></div>
          <label className="top-search">
            <Search size={17} />
            <input
              value={search}
              ref={searchInput}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Поиск по разделу"
              aria-label="Поиск по разделу"
            />
            <kbd>Ctrl K</kbd>
          </label>
          {installPrompt && (
            <button
              className="install-button"
              onClick={async () => {
                await installPrompt.prompt();
                await installPrompt.userChoice;
                setInstallPrompt(null);
              }}
            >
              Установить
            </button>
          )}
          <button className="theme-toggle" onClick={toggleTheme} aria-label={theme === "dark" ? "Включить светлую тему" : "Включить тёмную тему"} title={theme === "dark" ? "Светлая тема" : "Тёмная тема"}>
            {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
          </button>
          {user ? (
            <>
              <button className="icon-button notification-button" onClick={() => changeSection("notifications")} aria-label="Уведомления">
                <Bell size={19} />
                {unread > 0 && <span className="notification-dot">{unread > 9 ? "9+" : unread}</span>}
              </button>
              <button className="icon-button" onClick={signOut} title="Выйти" aria-label="Выйти из аккаунта">
                <LogOut size={19} />
              </button>
            </>
          ) : (
            <button className="top-login" onClick={() => setAuthOpen(true)}>Войти</button>
          )}
        </header>

        <main className="page-content"><ErrorBoundary>{page}</ErrorBoundary></main>
        <footer className="footer">
          <span>© {new Date().getFullYear()} ZAL</span>
          <span>Сильнее, чем вчера<span className="footer-dot">.</span></span>
        </footer>
      </div>

      {toast && <div className={`toast toast-${toast.tone}`} role="status">{toast.text}</div>}
      {authOpen && (
        <AuthModal
          initialMode={authMode}
          onClose={() => setAuthOpen(false)}
          onSuccess={handleLogin}
          notify={notify}
          setMode={setAuthMode}
        />
      )}
      {user && (
        <button className="floating-logout" onClick={signOut} title="Выйти">
          <LogOut size={17} />
        </button>
      )}
    </div>
  );
}

type PageProps = {
  user: User | null;
  notify: (text: string, tone?: Toast["tone"]) => void;
  openAuth: () => void;
  search: string;
  onNavigate?: (section: Section) => void;
};

function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}

function LoadingLine() {
  return <div className="loading-line"><span /></div>;
}

function EmptyState({ title, note }: { title: string; note: string }) {
  return <div className="empty-state"><span className="empty-icon"><CircleHelp size={22} /></span><strong>{title}</strong><p>{note}</p></div>;
}

function HomePage({
  user,
  openAuth,
  onNavigate,
}: PageProps & { onNavigate: (section: Section) => void }) {
  const { data: profile } = useRemote<Profile>("/users/me/profile", Boolean(user));
  const { data: classes } = useRemote<GymClass[]>("/classes");
  const { data: promos } = useRemote<Promotion[]>("/promotions");
  const upcoming = (classes ?? [])
    .filter((item) => new Date(item.start_time).getTime() > Date.now())
    .slice(0, 3);
  const membership = profile?.active_memberships[0];
  const displayName = user?.first_name ?? "Твоя следующая версия";

  return (
    <div className="home-page">
      <section className="hero-panel">
        <div className="hero-copy">
          <span className="hero-kicker"><span className="live-dot" /> ТВОЙ КЛУБ. ТВОЙ ТЕМП.</span>
          <h1>{user ? <>Привет, {displayName}<span className="yellow-period">.</span></> : <>Стань сильнее<br />с каждым днём<span className="yellow-period">.</span></>}</h1>
          <p>Тренируйся осознанно. Двигайся к своим целям. Мы поможем на каждом шаге.</p>
          <div className="hero-actions">
            <button className="button button-yellow" onClick={() => onNavigate("schedule")}>Выбрать тренировку <ArrowRight size={17} /></button>
            {!user && <button className="button button-ghost" onClick={openAuth}>Создать аккаунт</button>}
          </div>
          <div className="hero-microcopy"><ShieldCheck size={15} /> Персональный кабинет участника клуба</div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="hero-ring hero-ring-one" />
          <div className="hero-ring hero-ring-two" />
          <div className="hero-glyph"><Dumbbell size={48} strokeWidth={1.5} /></div>
          <div className="hero-art-label">MOVE<br />WITH<br /><span>PURPOSE</span></div>
          <div className="hero-index">01 — 04</div>
        </div>
        <div className="hero-foot"><span>24° 59′ 02″ N</span><span>EST. FOR YOUR NEXT LEVEL</span></div>
      </section>

      <div className="section-title-row">
        <div><div className="eyebrow">ТВОЙ РИТМ</div><h2>Путь к результату</h2></div>
        <button className="text-button" onClick={() => onNavigate(user ? "profile" : "memberships")}>Подробнее <ArrowUpRight size={16} /></button>
      </div>
      <section className="stats-grid">
        <StatCard label="Тренировок посещено" value={user ? String(profile?.attended_count ?? "—") : "—"} icon={<Dumbbell size={18} />} trend="Каждая — шаг вперёд" />
        <StatCard label="Абонемент" value={membership?.name ?? (user ? "Нет активного" : "Войти")} icon={<TicketPercent size={18} />} trend={membership ? `до ${formatDate(membership.end_date)}` : "Начни с первого визита"} />
        <StatCard label="Осталось визитов" value={membership?.visits_remaining == null ? (membership ? "∞" : "—") : String(membership.visits_remaining)} icon={<Target size={18} />} trend={membership?.visit_limit ? `из ${membership.visit_limit} посещений` : "Без ограничений"} />
        <StatCard label="Следующая тренировка" value={profile?.booked_classes[0] ? formatDate(profile.booked_classes[0].start_time) : "—"} icon={<CalendarDays size={18} />} trend={profile?.booked_classes[0]?.class_name ?? "Забронируй занятие"} />
      </section>

      <div className="home-columns">
        <section className="panel upcoming-panel">
          <div className="panel-heading"><div><div className="eyebrow">ВЫБИРАЙ И ДЕЙСТВУЙ</div><h2>Ближайшие занятия</h2></div><button className="icon-link" onClick={() => onNavigate("schedule")} aria-label="Расписание"><ArrowUpRight size={19} /></button></div>
          {upcoming.length ? upcoming.map((item, index) => (
            <div className="upcoming-row" key={item.id}>
              <span className={`class-index class-index-${index + 1}`}>0{index + 1}</span>
              <div className="upcoming-name"><strong>{item.class_name}</strong><small>{item.instructor_name} · {item.room}</small></div>
              <div className="upcoming-time"><strong>{new Intl.DateTimeFormat("ru-RU", { hour: "2-digit", minute: "2-digit" }).format(new Date(item.start_time))}</strong><small>{formatDate(item.start_time)}</small></div>
              <ChevronRight size={17} className="muted-icon" />
            </div>
          )) : <EmptyState title="Расписание скоро появится" note="Загляни позже — новые занятия уже готовятся." />}
        </section>
        <section className="promo-feature">
          <div className="promo-feature-label"><TicketPercent size={15} /> ПРЕДЛОЖЕНИЕ МЕСЯЦА</div>
          <div className="promo-feature-content">
            <span className="promo-spark">✳</span>
            <h2>{promos?.[0]?.name ?? "Начни свой путь"}</h2>
            <p>{promos?.[0]?.description ?? "Открой для себя тренировки, которые дают результат."}</p>
            <button className="button button-dark" onClick={() => onNavigate("promotions")}>Узнать больше <ArrowRight size={16} /></button>
          </div>
          <span className="promo-feature-number">Z·01</span>
        </section>
      </div>
      <div className="home-bottom-prompt"><span><span className="prompt-icon"><Target size={18} /></span><strong>Есть цель? Давай зафиксируем.</strong><small>Отслеживай прогресс и отмечай новые рекорды.</small></span><button className="text-button" onClick={() => user ? onNavigate("goals") : openAuth()}>Мои цели <ArrowRight size={16} /></button></div>
    </div>
  );
}

function StatCard({ label, value, icon, trend }: { label: string; value: string; icon: React.ReactNode; trend: string }) {
  return <article className="stat-card"><div className="stat-top"><span className="stat-icon">{icon}</span><span className="stat-arrow"><ArrowUpRight size={15} /></span></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-trend">{trend}</div></article>;
}

function SchedulePage({ user, notify, openAuth, search }: PageProps) {
  const { data: classes, loading, error, reload } = useRemote<GymClass[]>("/classes");
  const { data: profile, reload: reloadProfile } = useRemote<Profile>("/users/me/profile", Boolean(user));
  const bookedIds = new Set((profile?.booked_classes ?? []).map((item) => item.id));
  const filtered = (classes ?? [])
    .filter((item) => new Date(item.start_time).getTime() > Date.now())
    .filter((item) => `${item.class_name} ${item.instructor_name} ${item.room}`.toLowerCase().includes(search.toLowerCase()));

  async function book(item: GymClass) {
    if (!user) {
      openAuth();
      return;
    }
    try {
      await request("/bookings", { method: "POST", body: jsonBody({ class_id: item.id }) });
      notify("Вы записаны на занятие");
      void reload();
      void reloadProfile();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function cancel(item: GymClass) {
    try {
      await request(`/users/me/bookings/${item.id}`, { method: "DELETE" });
      notify("Запись отменена");
      void reload();
      void reloadProfile();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  return (
    <>
      <PageHeading eyebrow="ВЫБИРАЙ СВОЙ РИТМ" title="Расписание" description="Найди подходящую тренировку и забронируй место." />
      <section className="panel schedule-panel">
        <div className="schedule-topline"><span><CalendarDays size={16} /> Ближайшие занятия</span><span className="schedule-count">{filtered.length} тренировок</span></div>
        {loading && <LoadingLine />}
        {error && <InlineError message={error} />}
        {!loading && filtered.length === 0 && <EmptyState title="Занятий пока нет" note="Попробуй изменить запрос или загляни позже." />}
        {filtered.map((item) => {
          const booked = bookedIds.has(item.id);
          return (
            <article className="schedule-row" key={item.id}>
              <div className="schedule-date"><strong>{new Intl.DateTimeFormat("ru-RU", { day: "2-digit" }).format(new Date(item.start_time))}</strong><span>{new Intl.DateTimeFormat("ru-RU", { month: "short" }).format(new Date(item.start_time)).replace(".", "")}</span></div>
              <div className="schedule-class"><strong>{item.class_name}</strong><span>{item.instructor_name}</span></div>
              <div className="schedule-detail"><Clock3 size={15} />{new Intl.DateTimeFormat("ru-RU", { hour: "2-digit", minute: "2-digit" }).format(new Date(item.start_time))}–{new Intl.DateTimeFormat("ru-RU", { hour: "2-digit", minute: "2-digit" }).format(new Date(item.end_time))}</div>
              <div className="schedule-detail"><UsersRound size={15} />{item.capacity} мест</div>
              <div className="schedule-room">{item.room}</div>
              <button className={`button ${booked ? "button-quiet" : "button-yellow"} button-small`} onClick={() => booked ? void cancel(item) : void book(item)}>
                {booked ? <><Check size={15} /> Записан</> : "Записаться"}
              </button>
            </article>
          );
        })}
      </section>
      <div className="info-strip"><CircleHelp size={18} /><span>Для записи на групповое занятие нужен активный абонемент в соответствующем направлении.</span><button className="text-button" onClick={openAuth}>Подробнее <ArrowRight size={15} /></button></div>
    </>
  );
}

function MembershipsPage({ user, notify, openAuth, search }: PageProps) {
  const { data: memberships, loading, error } = useRemote<Membership[]>("/memberships");
  const { data: profile, reload: reloadProfile } = useRemote<Profile>("/users/me/profile", Boolean(user));

  async function purchase(item: Membership) {
    if (!user) {
      openAuth();
      return;
    }
    try {
      const result = await request<{ message: string }>("/purchase", {
        method: "POST",
        body: jsonBody({ membership_id: item.id }),
      });
      notify(result.message);
      void reloadProfile();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  const visible = (memberships ?? []).filter((item) => `${item.name} ${item.description ?? ""}`.toLowerCase().includes(search.toLowerCase()));
  return (
    <>
      <PageHeading eyebrow="ТВОЙ ДОСТУП К РЕЗУЛЬТАТУ" title="Абонементы" description="Выбери формат, который подходит твоим целям." />
      {profile?.active_memberships.length ? <div className="active-memberships">{profile.active_memberships.map((item) => <span className="active-plan" key={item.user_membership_id}><Check size={15} />Активен: <strong>{item.name}</strong> · до {formatDate(item.end_date)}{item.visits_remaining !== null && ` · осталось ${item.visits_remaining} посещений`}</span>)}</div> : null}
      {loading && <LoadingLine />}
      {error && <InlineError message={error} />}
      <div className="membership-grid">
        {visible.map((item, index) => (
          <article className={`membership-card ${index === 1 ? "membership-card-featured" : ""}`} key={item.id}>
            {index === 1 && <span className="popular-tag">ВЫБОР УЧАСТНИКОВ</span>}
            <div className="membership-icon"><TicketPercent size={19} /></div>
            <div className="eyebrow">АБОНЕМЕНТ · {item.duration_days} ДНЕЙ</div>
            <h2>{item.name}</h2>
            <p>{item.description || "Доступ к тренировкам и инфраструктуре клуба."}</p>
            <div className="membership-price">{formatPrice(item.price)}<small> ₽</small></div>
            <div className="membership-meta"><span><Check size={15} />{item.visit_limit ? `${item.visit_limit} посещений` : "Безлимитные посещения"}</span><span><Check size={15} />Действует {item.duration_days} дней</span></div>
            <button className={`button ${index === 1 ? "button-yellow" : "button-outline"} button-wide`} onClick={() => void purchase(item)}>Выбрать абонемент <ArrowRight size={16} /></button>
          </article>
        ))}
      </div>
      {!loading && !visible.length && <EmptyState title="Ничего не найдено" note="Измени поисковый запрос." />}
      <p className="fine-print"><Wallet size={15} /> Оплата покупки абонемента производится с баланса аккаунта. Пополнение баланса уточни у администратора клуба.</p>
    </>
  );
}

type AiMessage = { role: "user" | "assistant"; content: string };

function TrainerAiChat({ onHighlight }: { onHighlight: (ids: number[]) => void }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<AiMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    setError("");
    const next: AiMessage[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setLoading(true);
    try {
      const result = await request<{ reply: string; trainer_ids: number[] }>("/ai/trainer-chat", {
        method: "POST",
        body: jsonBody({ messages: next }),
      });
      setMessages([...next, { role: "assistant", content: result.reply }]);
      onHighlight(result.trainer_ids);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setMessages([]);
    setError("");
    setInput("");
    onHighlight([]);
  }

  return (
    <div className="ai-chat-widget">
      <button className="ai-chat-toggle" onClick={() => setOpen((o) => !o)}>
        <span className="ai-chat-toggle-icon">✦</span>
        <span>Подобрать тренера с помощью AI</span>
        <span className="ai-chat-toggle-arrow">{open ? "↑" : "↓"}</span>
      </button>
      {open && (
        <div className="ai-chat-body">
          <div className="ai-chat-messages">
            {messages.length === 0 && (
              <div className="ai-chat-hint">
                Напишите что хотите тренировать — например, «хочу качать ноги и спину» или «ищу тренера по йоге для начинающих».
              </div>
            )}
            {messages.map((msg, i) => (
              <div key={i} className={`ai-msg ai-msg-${msg.role}`}>
                <span className="ai-msg-label">{msg.role === "user" ? "Вы" : "AI"}</span>
                <p>{msg.content}</p>
              </div>
            ))}
            {loading && (
              <div className="ai-msg ai-msg-assistant ai-msg-loading">
                <span className="ai-msg-label">AI</span>
                <p>Подбираю тренера<span className="ai-dots"><span /><span /><span /></span></p>
              </div>
            )}
            {error && <div className="ai-chat-error">{error}</div>}
            <div ref={bottomRef} />
          </div>
          <div className="ai-chat-input-row">
            <input
              className="ai-chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }}
              placeholder="Что хотите тренировать?"
              disabled={loading}
              maxLength={500}
            />
            <button className="button button-yellow button-small" onClick={() => void send()} disabled={loading || !input.trim()}>
              <Send size={15} />
            </button>
            {messages.length > 0 && (
              <button className="button button-quiet button-small" onClick={reset} title="Начать заново">
                <X size={15} />
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CatalogPage({ section, user, notify, openAuth, search }: PageProps & { section: "directions" | "trainers" | "promotions" | "events" }) {
  const config = {
    directions: { path: "/directions", eyebrow: "ДВИГАЙСЯ ПО-СВОЕМУ", title: "Направления", description: "Найди тренировку, которая заряжает именно тебя." },
    trainers: { path: "/trainers", eyebrow: "ТВОЯ КОМАНДА ПОДДЕРЖКИ", title: "Тренеры", description: "Опыт, внимание и движение к твоим целям." },
    promotions: { path: "/promotions", eyebrow: "БОЛЬШЕ ВОЗМОЖНОСТЕЙ", title: "Акции клуба", description: "Хороший повод начать или продолжить тренироваться." },
    events: { path: "/competitions", eyebrow: "ВЫХОДИ НА НОВЫЙ УРОВЕНЬ", title: "События и соревнования", description: "Проверь себя, поддержи команду и раздели победу." },
  }[section];
  const { data, loading, error, reload } = useRemote<Array<Direction | Trainer | Promotion | Competition>>(config.path);
  const filtered = (data ?? []).filter((item) => JSON.stringify(item).toLowerCase().includes(search.toLowerCase()));
  const [highlightedIds, setHighlightedIds] = useState<Set<number>>(new Set());

  async function join(eventId: number) {
    if (!user) { openAuth(); return; }
    try {
      const result = await request<{ message: string }>("/competitions/register", { method: "POST", body: jsonBody({ competition_id: eventId }) });
      notify(result.message);
      void reload();
    } catch (error) { notify(errorText(error), "error"); }
  }

  return (
    <>
      <PageHeading eyebrow={config.eyebrow} title={config.title} description={config.description} />
      {section === "trainers" && (
        <TrainerAiChat onHighlight={(ids) => setHighlightedIds(new Set(ids))} />
      )}
      {loading && <LoadingLine />}
      {error && <InlineError message={error} />}
      <div className={`catalog-grid catalog-${section}`}>
        {filtered.map((item, index) => {
          if (section === "directions") {
            const direction = item as Direction;
            return <article className="direction-card" key={direction.id}><div className="direction-number">0{index + 1}</div><span className="direction-symbol"><Dumbbell size={22} /></span><h2>{direction.name}</h2><p>{direction.description || "Найди свой темп и почувствуй силу движения."}</p><span className="direction-link">Исследовать <ArrowUpRight size={16} /></span></article>;
          }
          if (section === "trainers") {
            const trainer = item as Trainer;
            const photoUrl = trainer.photo_url ? apiUrl(trainer.photo_url) : "";
            const initials = `${trainer.first_name?.[0] ?? ""}${trainer.last_name?.[0] ?? ""}` || "?";
            const highlighted = highlightedIds.has(trainer.id);
            return <article className={`trainer-card ${highlighted ? "trainer-card-highlighted" : ""}`} key={trainer.id}><div className="trainer-photo">{photoUrl ? <img src={photoUrl} alt={`${trainer.first_name} ${trainer.last_name}`} onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} /> : <span>{initials}</span>}<div className="trainer-photo-mark">ZAL COACH</div></div><div className="trainer-copy"><h2>{trainer.first_name} {trainer.last_name}</h2><strong>{trainer.specialization || "Персональные тренировки"}</strong><p>{trainer.bio || "Поможет поставить цель и двигаться к ней шаг за шагом."}</p></div></article>;
          }
          if (section === "promotions") {
            const promotion = item as Promotion;
            const discount = promotion.discount_percent != null ? `${promotion.discount_percent}%` : promotion.discount_fixed != null ? `${formatPrice(promotion.discount_fixed)} ₽` : "ZAL";
            return <article className="promotion-card" key={promotion.id}><div className="promotion-disc">{discount}</div><div className="promotion-copy"><h2>{promotion.name}</h2><p>{promotion.description || "Узнай подробности у администратора клуба."}</p><span className="promotion-valid">{promotion.valid_until ? `До ${formatDate(promotion.valid_until)}` : "Пока действует акция"}</span></div></article>;
          }
          const competition = item as Competition;
          return <article className="event-card" key={competition.id}><div className="event-date"><span>{new Intl.DateTimeFormat("ru-RU", { month: "short" }).format(new Date(competition.event_date)).replace(".", "")}</span><strong>{new Intl.DateTimeFormat("ru-RU", { day: "2-digit" }).format(new Date(competition.event_date))}</strong></div><div className="event-copy"><h2>{competition.name}</h2><p>{competition.description || "Подробности можно узнать у команды клуба."}</p></div><button className="button button-outline button-small" disabled={!competition.is_open} onClick={() => void join(competition.id)}>{competition.is_open ? "Участвовать" : "Закрыта"}</button></article>;
        })}
      </div>
      {!loading && !filtered.length && <EmptyState title="Пока здесь пусто" note="Попробуй изменить запрос или загляни позже." />}
    </>
  );
}

function ReviewsPage({ user, notify, openAuth, search }: PageProps) {
  const { data: reviews, loading, error } = useRemote<Review[]>("/reviews");

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!user) {
      openAuth();
      return;
    }
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await request("/reviews", {
        method: "POST",
        body: jsonBody({ text: form.get("text"), rating: Number(form.get("rating")) }),
      });
      notify("Отзыв отправлен на модерацию");
      formElement.reset();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  const filtered = (reviews ?? []).filter((item) =>
    `${item.author_name ?? ""} ${item.text}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeading eyebrow="СЛОВА, КОТОРЫЕ ВДОХНОВЛЯЮТ" title="Отзывы участников" description="Впечатления тех, кто уже выбрал движение." />
      {user && <form className="panel review-form" onSubmit={(event) => void submitReview(event)}><div><div className="eyebrow">ПОДЕЛИСЬ ВПЕЧАТЛЕНИЕМ</div><h2>Как тебе тренировки в ZAL?</h2></div><div className="review-form-fields"><select name="rating" defaultValue="5" aria-label="Оценка"><option value="5">5 — отлично</option><option value="4">4 — хорошо</option><option value="3">3 — нормально</option><option value="2">2 — плохо</option><option value="1">1 — очень плохо</option></select><textarea name="text" rows={3} required minLength={3} maxLength={2000} placeholder="Расскажи о своём опыте..." /></div><button className="button button-yellow" type="submit">Отправить отзыв <ArrowRight size={16} /></button><small>После проверки администрацией отзыв появится в списке.</small></form>}
      {!user && <div className="review-join"><span>Тренируешься в клубе?</span><button className="text-button" onClick={openAuth}>Войти и оставить отзыв <ArrowRight size={15} /></button></div>}
      {loading && <LoadingLine />}{error && <InlineError message={error} />}
      <div className="reviews-grid">{filtered.map((review) => <article className="review-card" key={review.id}><div className="review-stars">{review.rating ? "★".repeat(review.rating) : "★★★★★"}</div><p>“{review.text}”</p><div className="review-author"><span className="avatar">{(review.author_name || "Z").slice(0, 1)}</span><span><strong>{review.author_name || "Участник клуба"}</strong><small>{formatDate(review.created_at)}</small></span><ShieldCheck size={17} className="review-verified" /></div></article>)}</div>
      {!loading && !filtered.length && <EmptyState title="Отзывов пока нет" note="Будь первым, кто поделится впечатлением." />}
    </>
  );
}

function GoalsPage({ user, notify, openAuth, search }: PageProps) {
  const { data: goals, loading, error, reload } = useRemote<Goal[]>("/goals", Boolean(user));
  const [formOpen, setFormOpen] = useState(false);

  async function createGoal(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await request("/goals", {
        method: "POST",
        body: jsonBody({
          title: form.get("title"),
          exercise: form.get("exercise"),
          target_value: Number(form.get("target_value")),
          unit: form.get("unit"),
          target_date: form.get("target_date") || null,
        }),
      });
      notify("Цель добавлена");
      setFormOpen(false);
      formElement.reset();
      void reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function addProgress(goal: Goal) {
    const raw = window.prompt(`Текущий результат по цели «${goal.title}» (${goal.unit}):`, String(goal.current_value ?? ""));
    if (raw === null) return;
    const value = Number(raw.replace(",", "."));
    if (!Number.isFinite(value) || value <= 0) {
      notify("Введи корректное значение больше нуля", "error");
      return;
    }
    try {
      await request(`/goals/${goal.id}/progress`, { method: "POST", body: jsonBody({ value }) });
      notify(value >= goal.target_value ? "Цель достигнута! Отличная работа." : "Прогресс сохранён");
      void reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function removeGoal(goal: Goal) {
    if (!window.confirm(`Удалить цель «${goal.title}»?`)) return;
    try {
      await request(`/goals/${goal.id}`, { method: "DELETE" });
      notify("Цель удалена");
      void reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  if (!user) return <LoginPrompt title="Твои цели" description="Войди, чтобы сохранять цели и отслеживать свой прогресс." openAuth={openAuth} />;
  const activeGoals = goals?.filter((item) => item.status === "ACTIVE") ?? [];
  const completedGoals = goals?.filter((item) => item.status !== "ACTIVE") ?? [];
  const visibleGoals = [...activeGoals, ...completedGoals].filter((goal) =>
    `${goal.title} ${goal.exercise}`.toLowerCase().includes(search.toLowerCase()),
  );
  const visibleActiveGoals = visibleGoals.filter((goal) => goal.status === "ACTIVE");
  const visibleCompletedGoals = visibleGoals.filter((goal) => goal.status !== "ACTIVE");
  return (
    <>
      <PageHeading eyebrow="МАЛЕНЬКИЕ ШАГИ. БОЛЬШИЕ РЕЗУЛЬТАТЫ." title="Мои цели" description="Фиксируй прогресс и отмечай, как далеко ты уже продвинулся." action={<button className="button button-yellow" onClick={() => setFormOpen(!formOpen)}><Plus size={17} /> Новая цель</button>} />
      {formOpen && <form className="panel goal-form" onSubmit={(event) => void createGoal(event)}><div className="form-grid"><label>Название цели<input name="title" placeholder="Например, мой новый рекорд" required maxLength={120} /></label><label>Упражнение<input name="exercise" placeholder="Жим лёжа" required maxLength={100} /></label><label>Целевой результат<input name="target_value" type="number" step="0.1" min="0.1" required /></label><label>Единица измерения<input name="unit" placeholder="кг" defaultValue="кг" required maxLength={20} /></label><label>Дата цели <span className="optional-label">необязательно</span><input name="target_date" type="date" min={new Date().toISOString().slice(0, 10)} /></label></div><div className="form-actions"><button type="button" className="button button-quiet" onClick={() => setFormOpen(false)}>Отмена</button><button className="button button-yellow" type="submit">Сохранить цель <ArrowRight size={16} /></button></div></form>}
      {loading && <LoadingLine />}
      {error && <InlineError message={error} />}
      {!loading && !goals?.length && <EmptyState title="Пока нет целей" note="Создай первую — например, установить новый рекорд в жиме лёжа." />}
      {!loading && Boolean(goals?.length) && visibleGoals.length === 0 && <EmptyState title="Цели не найдены" note="Попробуй изменить поисковый запрос." />}
      <div className="goals-grid">{visibleActiveGoals.map((goal) => {
        const current = goal.current_value ?? 0;
        const percentage = Math.min(100, Math.round((current / goal.target_value) * 100));
        return <article className="goal-card" key={goal.id}><div className="goal-card-top"><span className="goal-icon"><Target size={19} /></span><button className="text-button danger-text" onClick={() => void removeGoal(goal)}>Удалить</button></div><div className="eyebrow">{goal.exercise}</div><h2>{goal.title}</h2><div className="goal-values"><strong>{current} <small>{goal.unit}</small></strong><span>цель {goal.target_value} {goal.unit}</span></div><div className="progress-track"><span style={{ width: `${percentage}%` }} /></div><div className="goal-progress-label"><span>{percentage}% выполнено</span><span>{goal.target_date ? `до ${formatDate(goal.target_date)}` : "без срока"}</span></div><button className="button button-outline button-wide" onClick={() => void addProgress(goal)}><Plus size={16} /> Записать прогресс</button></article>;
      })}</div>
      {visibleCompletedGoals.length > 0 && <section className="completed-section"><div className="eyebrow">ТЫ ЭТО СДЕЛАЛ</div><h2>Достигнутые цели</h2><div className="completed-list">{visibleCompletedGoals.map((goal) => <div key={goal.id}><span className="completed-check"><Check size={15} /></span><strong>{goal.title}</strong><span>{goal.exercise} · {goal.target_value} {goal.unit}</span></div>)}</div></section>}
    </>
  );
}

function SupportPage({ user, notify, openAuth, search }: PageProps) {
  const basePath = user?.role === "admin" ? "/admin/support/conversations" : "/support/conversations";
  const { data: conversations, loading, error, reload } = useRemote<Conversation[]>(basePath, Boolean(user));
  const [active, setActive] = useState<number | null>(null);
  const [messages, setMessages] = useState<SupportMessage[]>([]);
  const [messageLoading, setMessageLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [subject, setSubject] = useState("");
  const [initialMessage, setInitialMessage] = useState("");
  const [draft, setDraft] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);

  const messagePath = active === null ? "" : `${user?.role === "admin" ? "/admin" : ""}/support/conversations/${active}/messages`;
  const visibleConversations = (conversations ?? []).filter((conversation) =>
    `${conversation.subject} ${conversation.requester_name ?? ""}`.toLowerCase().includes(search.toLowerCase()),
  );
  const refreshMessages = useCallback(async (quiet = false) => {
    if (!messagePath) return;
    if (!quiet) setMessageLoading(true);
    try {
      setMessages(await request<SupportMessage[]>(messagePath));
    } catch (error) {
      if (!quiet) notify(errorText(error), "error");
    } finally {
      if (!quiet) setMessageLoading(false);
    }
  }, [messagePath, notify]);

  useEffect(() => {
    setMessages([]);
    void refreshMessages();
    if (!active) return;
    const timer = window.setInterval(() => void refreshMessages(true), 6000);
    return () => window.clearInterval(timer);
  }, [active, refreshMessages]);

  async function createConversation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const created = await request<Conversation>("/support/conversations", {
        method: "POST",
        body: jsonBody({ subject, message: initialMessage }),
      });
      setSubject("");
      setInitialMessage("");
      setCreating(false);
      setActive(created.id);
      void reload();
      notify("Обращение отправлено");
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active || sending || (!draft.trim() && files.length === 0)) return;
    setSending(true);
    try {
      if (files.length) {
        const body = new FormData();
        body.append("body", draft);
        files.forEach((file) => body.append("files", file));
        await upload(`${messagePath}/attachments`, body);
      } else {
        await request(messagePath, { method: "POST", body: jsonBody({ body: draft }) });
      }
      setDraft("");
      setFiles([]);
      await refreshMessages();
      void reload();
    } catch (error) {
      notify(errorText(error), "error");
    } finally {
      setSending(false);
    }
  }

  async function updateStatus(conversation: Conversation) {
    const status = conversation.status === "OPEN" ? "CLOSED" : "OPEN";
    try {
      await request(`/admin/support/conversations/${conversation.id}`, {
        method: "PATCH",
        body: jsonBody({ status }),
      });
      notify(status === "CLOSED" ? "Обращение закрыто" : "Обращение открыто");
      void reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  if (!user) return <LoginPrompt title="Поддержка клуба" description="Войди, чтобы написать администрации и посмотреть свои обращения." openAuth={openAuth} />;

  return (
    <>
      <PageHeading eyebrow="МЫ НА СВЯЗИ" title="Поддержка" description={user.role === "admin" ? "Обращения участников клуба." : "Напиши администрации — ответ появится здесь."} action={user.role !== "admin" && <button className="button button-yellow" onClick={() => setCreating(!creating)}><Plus size={17} /> Новое обращение</button>} />
      {creating && <form className="panel create-conversation" onSubmit={(event) => void createConversation(event)}><label>Тема<input value={subject} onChange={(event) => setSubject(event.target.value)} maxLength={120} placeholder="Например, вопрос по абонементу" required /></label><label>Сообщение<textarea value={initialMessage} onChange={(event) => setInitialMessage(event.target.value)} maxLength={5000} placeholder="Опиши, чем мы можем помочь" required rows={3} /></label><div className="form-actions"><button className="button button-yellow" type="submit">Отправить обращение <ArrowRight size={16} /></button></div></form>}
      {error && <InlineError message={error} />}
      <div className="support-layout">
        <section className="panel conversation-panel"><div className="conversation-heading"><strong>Обращения</strong><span>{visibleConversations.length}</span></div>{loading && <LoadingLine />}{!loading && !visibleConversations.length && <EmptyState title={conversations?.length ? "Ничего не найдено" : "Обращений пока нет"} note={conversations?.length ? "Измени поисковый запрос." : "Напиши нам — мы рядом."} />}{visibleConversations.map((conversation) => <button className={`conversation-row ${active === conversation.id ? "conversation-active" : ""}`} key={conversation.id} onClick={() => setActive(conversation.id)}><span className="conversation-icon"><MessageCircle size={17} /></span><span className="conversation-copy"><strong>{conversation.subject}</strong><small>{user.role === "admin" ? conversation.requester_name : `Обновлено ${formatDateTime(conversation.updated_at)}`}</small></span><span className={`status-pill ${conversation.status === "OPEN" ? "status-open" : "status-closed"}`}>{conversation.status === "OPEN" ? "Открыто" : "Закрыто"}</span></button>)}</section>
        <section className="panel chat-panel">
          {active === null ? <div className="chat-placeholder"><span className="empty-icon"><MessageCircle size={22} /></span><strong>Выбери обращение</strong><p>История сообщений появится здесь.</p></div> : <>
            <div className="chat-heading"><div><div className="eyebrow">ОБРАЩЕНИЕ №{active}</div><strong>{conversations?.find((item) => item.id === active)?.subject}</strong></div>{user.role === "admin" && <button className="button button-quiet button-small" onClick={() => { const conversation = conversations?.find((item) => item.id === active); if (conversation) void updateStatus(conversation); }}>{conversations?.find((item) => item.id === active)?.status === "OPEN" ? "Закрыть" : "Открыть"}</button>}</div>
            <div className="messages-area">{messageLoading && <LoadingLine />}{messages.map((message) => <article className={`message-bubble ${message.sender_role === "admin" ? "message-staff" : "message-client"}`} key={message.id}><div className="message-author">{message.sender_name}<time>{formatDateTime(message.created_at)}</time></div>{message.body && <p>{message.body}</p>}{message.attachments.map((file) => <SupportAttachmentView key={file.id} file={file} />)}</article>)}{!messageLoading && messages.length === 0 && <EmptyState title="Сообщений пока нет" note="Начни разговор — команда клуба ответит здесь." />}</div>
            {conversations?.find((item) => item.id === active)?.status === "OPEN" ? <form className="message-form" onSubmit={(event) => void sendMessage(event)}><label className="attachment-picker" title="Прикрепить файлы"><Paperclip size={18} /><input type="file" multiple accept="image/*,video/*,audio/*,.pdf,.txt,.csv,.doc,.docx,.xls,.xlsx" onChange={(event) => setFiles(Array.from(event.target.files ?? []))} /></label><div className="message-input-wrap">{files.length > 0 && <div className="selected-files">{files.map((file) => file.name).join(", ")} <button type="button" onClick={() => setFiles([])} aria-label="Убрать файлы"><X size={13} /></button></div>}<input value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Написать сообщение..." maxLength={5000} /></div><button className="send-button" type="submit" disabled={sending || (!draft.trim() && files.length === 0)} aria-label="Отправить"><Send size={17} /></button></form> : <div className="closed-notice">Обращение закрыто. Напиши администрации, если нужна дополнительная помощь.</div>}
          </>}
        </section>
      </div>
    </>
  );
}

function SupportAttachmentView({ file }: { file: SupportMessage["attachments"][number] }) {
  const [src, setSrc] = useState("");
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    void downloadAttachment(file.download_url)
      .then((url) => {
        objectUrl = url;
        if (active) setSrc(url);
        else URL.revokeObjectURL(url);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [attempt, file.download_url]);

  if (!src) {
    return <button className="attachment-link" onClick={() => { setFailed(false); setAttempt((value) => value + 1); }}><FileText size={15} />{failed ? `Повторить загрузку: ${file.filename}` : `Загрузка: ${file.filename}`}</button>;
  }
  if (file.content_type.startsWith("image/")) {
    return <a className="attachment-preview" href={src} target="_blank" rel="noreferrer" aria-label={`Открыть ${file.filename}`}><img src={src} alt={file.filename} /></a>;
  }
  if (file.content_type.startsWith("video/")) {
    return <video className="support-media" src={src} controls preload="metadata" />;
  }
  if (file.content_type.startsWith("audio/")) {
    return <audio className="support-media" src={src} controls preload="metadata" />;
  }
  return <a className="attachment-link" href={src} target="_blank" rel="noreferrer"><FileText size={15} />{file.filename}</a>;
}

function NotificationsPage({ user, notify, openAuth, onChanged, search }: PageProps & { onChanged: () => void }) {
  const { data: notifications, loading, error, reload, setData } = useRemote<Notification[]>("/users/me/notifications", Boolean(user));

  async function markRead(item: Notification) {
    if (item.is_read) return;
    try {
      await request(`/notifications/${item.id}/read`, { method: "PATCH" });
      setData((current) => current?.map((notification) => notification.id === item.id ? { ...notification, is_read: true } : notification) ?? null);
      onChanged();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function markAllRead() {
    for (const item of notifications ?? []) {
      if (!item.is_read) {
        try {
          await request(`/notifications/${item.id}/read`, { method: "PATCH" });
        } catch (error) {
          notify(errorText(error), "error");
          return;
        }
      }
    }
    await reload();
    onChanged();
  }

  const visibleNotifications = (notifications ?? []).filter((item) =>
    `${item.type} ${item.message}`.toLowerCase().includes(search.toLowerCase()),
  );

  if (!user) return <LoginPrompt title="Уведомления" description="Войди, чтобы просматривать сообщения от клуба." openAuth={openAuth} />;
  return <><PageHeading eyebrow="ВАЖНОЕ В ОДНОМ МЕСТЕ" title="Уведомления" description="Новости, ответы администрации и обновления аккаунта." action={notifications?.some((item) => !item.is_read) && <button className="button button-quiet" onClick={() => void markAllRead()}>Прочитать все <Check size={15} /></button>} />{loading && <LoadingLine />}{error && <InlineError message={error} />}{visibleNotifications.length ? <div className="notification-list">{visibleNotifications.map((item) => <button className={`notification-item ${item.is_read ? "notification-read" : ""}`} key={item.id} onClick={() => void markRead(item)}><span className="notification-icon"><Bell size={17} /></span><span className="notification-copy"><strong>{item.type === "support_message" ? "Сообщение поддержки" : "Уведомление клуба"}</strong><span>{item.message}</span><small>{formatDateTime(item.created_at)}</small></span>{!item.is_read && <span className="unread-dot" />}</button>)}</div> : !loading && <EmptyState title={notifications?.length ? "Ничего не найдено" : "Пока тихо"} note={notifications?.length ? "Измени поисковый запрос." : "Когда появятся новости или ответы, они отобразятся здесь."} />}</>;
}

function ProfilePage({ user, notify, openAuth }: PageProps) {
  const { data: profile, loading, error } = useRemote<Profile>("/users/me/profile", Boolean(user));
  const { data: balance } = useRemote<{ amount: number }>("/users/me/balance", Boolean(user));
  const [twofaLoading, setTwofaLoading] = useState(false);
  const [twofaEnabled, setTwofaEnabled] = useState<boolean | null>(null);

  // Синхронизируем локальное состояние с пришедшим из user
  const currentTwofa = twofaEnabled !== null ? twofaEnabled : (user?.twofa_enabled ?? false);

  async function toggleTwofa() {
    setTwofaLoading(true);
    try {
      const result = await request<{ twofa_enabled: boolean; message: string }>("/auth/2fa/toggle", { method: "POST" });
      setTwofaEnabled(result.twofa_enabled);
      notify(result.message);
    } catch (caught) {
      notify(errorText(caught), "error");
    } finally {
      setTwofaLoading(false);
    }
  }

  if (!user) return <LoginPrompt title="Личный кабинет" description="Войди, чтобы посмотреть свои абонементы, баланс и занятия." openAuth={openAuth} />;
  return (
    <>
      <PageHeading eyebrow="ТВОЙ АККАУНТ" title="Личный кабинет" description="Информация о профиле и твоей активности в клубе." />
      {loading && <LoadingLine />}
      {error && <InlineError message={error} />}
      <div className="profile-layout">
        <section className="panel profile-card">
          <div className="profile-avatar">{user.first_name?.[0] ?? ""}{user.last_name?.[0] ?? ""}</div>
          <div className="eyebrow">УЧАСТНИК ZAL</div>
          <h2>{user.first_name} {user.last_name}</h2>
          <p>{user.email}</p>
          {user.phone_number && <p>{user.phone_number}</p>}
          <span className="profile-role"><ShieldCheck size={14} />{user.role === "admin" ? "Администратор" : "Аккаунт клуба"}</span>
        </section>
        <section className="panel profile-info">
          <div className="panel-heading">
            <div><div className="eyebrow">АКТИВНОСТЬ</div><h2>Твоя статистика</h2></div>
            <Dumbbell size={19} />
          </div>
          <div className="profile-stat-line"><span>Посещено тренировок</span><strong>{profile?.attended_count ?? 0}</strong></div>
          <div className="profile-stat-line"><span>Баланс</span><strong>{formatPrice(balance?.amount ?? 0)} ₽</strong></div>
          <div className="eyebrow membership-subheading">АКТИВНЫЕ АБОНЕМЕНТЫ</div>
          {profile?.active_memberships.length
            ? profile.active_memberships.map((membership) => (
                <div className="profile-membership" key={membership.user_membership_id}>
                  <span><TicketPercent size={16} /></span>
                  <div>
                    <strong>{membership.name}</strong>
                    <small>До {formatDate(membership.end_date)}{membership.visits_remaining != null && ` · осталось ${membership.visits_remaining} посещений`}</small>
                  </div>
                </div>
              ))
            : (
              <div className="profile-empty">
                Нет активного абонемента.{" "}
                <button className="text-button" onClick={() => notify("Открой раздел «Абонементы», чтобы посмотреть тарифы.")}>
                  Посмотреть тарифы <ArrowRight size={14} />
                </button>
              </div>
            )
          }
        </section>
      </div>
      <section className="panel profile-security">
        <div className="panel-heading">
          <div><div className="eyebrow">БЕЗОПАСНОСТЬ</div><h2>Двухфакторная аутентификация</h2></div>
          <ShieldCheck size={19} />
        </div>
        <p>При входе на указанный email будет отправлен одноразовый код подтверждения. Это защищает аккаунт даже если пароль окажется скомпрометирован.</p>
        <div className="twofa-row">
          <div className="twofa-status">
            <span className={`status-pill ${currentTwofa ? "status-open" : "status-closed"}`}>
              {currentTwofa ? "Включена" : "Выключена"}
            </span>
            <span className="twofa-email">{user.email}</span>
          </div>
          <button
            className={`button ${currentTwofa ? "button-quiet" : "button-yellow"} button-small`}
            onClick={() => void toggleTwofa()}
            disabled={twofaLoading}
          >
            {twofaLoading ? "Подождите..." : currentTwofa ? "Выключить" : "Включить 2FA"}
          </button>
        </div>
      </section>
      <section className="panel booked-panel">
        <div className="panel-heading">
          <div><div className="eyebrow">В ТВОЁМ КАЛЕНДАРЕ</div><h2>Предстоящие занятия</h2></div>
          <CalendarDays size={19} />
        </div>
        {profile?.booked_classes.length
          ? profile.booked_classes.map((item) => (
              <div className="booked-row" key={item.id}>
                <span className="booked-date">{formatDate(item.start_time)}</span>
                <strong>{item.class_name}</strong>
                <span>{item.instructor_name}</span>
                <span>{formatDateTime(item.start_time)}</span>
              </div>
            ))
          : <EmptyState title="Пока нет записей" note="Выбери тренировку в расписании — и она появится здесь." />
        }
      </section>
    </>
  );
}

function AdminPage({ user, notify, openAuth, onNavigate, search }: PageProps) {
  const [tab, setTab] = useState<"reviews" | "users">("reviews");
  const reviews = useRemote<Review[]>("/admin/reviews", Boolean(user?.role === "admin" && tab === "reviews"));
  const users = useRemote<AdminUser[]>("/admin/users", Boolean(user?.role === "admin" && tab === "users"));
  if (!user) return <LoginPrompt title="Панель администратора" description="Войди в аккаунт администратора, чтобы управлять клубом." openAuth={openAuth} />;
  if (user.role !== "admin") return <EmptyState title="Нет доступа" note="Этот раздел доступен только администратору клуба." />;

  async function moderate(review: Review, action: "approve" | "reject") {
    try {
      await request(`/admin/reviews/${review.id}?action=${action}`, { method: "PATCH" });
      notify(action === "approve" ? "Отзыв опубликован" : "Отзыв отклонён");
      void reviews.reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  async function toggleBlock(account: AdminUser) {
    const reason = account.is_blocked ? null : window.prompt("Причина блокировки:");
    if (!account.is_blocked && reason === null) return;
    try {
      await request(`/users/${account.id}/block`, {
        method: "PATCH",
        body: jsonBody({ blocked: !account.is_blocked, reason }),
      });
      notify(account.is_blocked ? "Доступ восстановлен" : "Аккаунт заблокирован");
      void users.reload();
    } catch (error) {
      notify(errorText(error), "error");
    }
  }

  const visibleReviews = (reviews.data ?? []).filter((review) =>
    `${review.author_name ?? ""} ${review.text}`.toLowerCase().includes(search.toLowerCase()),
  );
  const visibleUsers = (users.data ?? []).filter((account) =>
    `${account.first_name} ${account.last_name} ${account.email} ${account.role}`.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <>
      <PageHeading eyebrow="УПРАВЛЕНИЕ КЛУБОМ" title="Панель администратора" description="Модерация отзывов и управление аккаунтами участников." />
      <div className="admin-tabs">
        <button className={tab === "reviews" ? "admin-tab-active" : ""} onClick={() => setTab("reviews")}><Star size={16} /> Отзывы на модерации</button>
        <button className={tab === "users" ? "admin-tab-active" : ""} onClick={() => setTab("users")}><UsersRound size={16} /> Участники</button>
        <button onClick={() => onNavigate?.("support")}><MessageCircle size={16} /> Обращения поддержки</button>
      </div>
      {tab === "reviews" ? (
        <>
          <div className="admin-summary"><strong>{visibleReviews.length}</strong><span>отзывов ожидают проверки</span></div>
          {reviews.loading && <LoadingLine />}
          {reviews.error && <InlineError message={reviews.error} />}
          {visibleReviews.length ? (
            <div className="admin-review-list">
              {visibleReviews.map((review) => (
                <article className="panel admin-review" key={review.id}>
                  <div className="review-meta"><strong>{review.author_name || "Участник клуба"}</strong><span>{review.rating ? `${"★".repeat(review.rating)}${"☆".repeat(5 - review.rating)}` : "Отзыв"}</span><small>{formatDateTime(review.created_at)}</small></div>
                  <p>{review.text}</p>
                  <div className="review-actions">
                    <button className="button button-quiet" onClick={() => void moderate(review, "reject")}>Отклонить</button>
                    <button className="button button-yellow button-small" onClick={() => void moderate(review, "approve")}><Check size={15} /> Опубликовать</button>
                  </div>
                </article>
              ))}
            </div>
          ) : !reviews.loading && <EmptyState title="Всё проверено" note={reviews.data?.length ? "Измени поисковый запрос." : "Новых отзывов на модерации нет."} />}
        </>
      ) : (
        <>
          <div className="admin-summary"><strong>{visibleUsers.length}</strong><span>аккаунтов в системе</span></div>
          {users.loading && <LoadingLine />}
          {users.error && <InlineError message={users.error} />}
          {visibleUsers.map((account) => (
            <div className="admin-user-row" key={account.id}>
              <span className="avatar">{account.first_name?.[0] ?? ""}{account.last_name?.[0] ?? ""}</span>
              <div className="admin-user-copy"><strong>{account.first_name} {account.last_name}</strong><small>{account.email} · {account.role}</small></div>
              <span className={`status-pill ${account.is_blocked ? "status-closed" : "status-open"}`}>{account.is_blocked ? "Заблокирован" : "Активен"}</span>
              <button className="button button-quiet button-small" onClick={() => void toggleBlock(account)}>{account.is_blocked ? "Разблокировать" : "Заблокировать"}</button>
            </div>
          ))}
          {!users.loading && !visibleUsers.length && <EmptyState title="Участники не найдены" note="Измени поисковый запрос." />}
        </>
      )}
    </>
  );
}

function LoginPrompt({ title, description, openAuth }: { title: string; description: string; openAuth: () => void }) {
  return <section className="login-prompt"><span className="prompt-icon"><UserRound size={21} /></span><div className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</div><h2>{title}</h2><p>{description}</p><button className="button button-yellow" onClick={openAuth}>Войти или зарегистрироваться <ArrowRight size={16} /></button></section>;
}

function InlineError({ message }: { message: string }) {
  return <div className="inline-error" role="alert">{message}</div>;
}

function AuthModal({
  initialMode,
  onClose,
  onSuccess,
  notify,
  setMode,
}: {
  initialMode: AuthMode;
  onClose: () => void;
  onSuccess: (user: User, token: string) => Promise<void>;
  notify: (text: string, tone?: Toast["tone"]) => void;
  setMode: (mode: AuthMode) => void;
}) {
  const [mode, setLocalMode] = useState(initialMode);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [twoFaMessage, setTwoFaMessage] = useState("");

  function switchMode(next: AuthMode) {
    setLocalMode(next);
    setMode(next);
    setError("");
    setChallengeId("");
    setTwoFaMessage("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    const form = new FormData(event.currentTarget);
    try {
      if (mode === "recovery") {
        if (!challengeId) {
          const result = await request<{ challenge_id: string; message: string }>("/auth/recovery/request", {
            method: "POST",
            body: jsonBody({ email: form.get("email") }),
          });
          setChallengeId(result.challenge_id);
          notify(result.message);
        } else {
          const result = await request<{ login: string; message: string }>("/auth/recovery/confirm", {
            method: "POST",
            body: jsonBody({
              challenge_id: challengeId,
              code: form.get("code"),
              new_password: form.get("new_password"),
            }),
          });
          notify(`Логин: ${result.login}. ${result.message}`);
          switchMode("login");
        }
        return;
      }

      if (mode === "register") {
        await request("/auth/register", {
          method: "POST",
          body: jsonBody({
            first_name: form.get("first_name"),
            last_name: form.get("last_name"),
            email: form.get("email"),
            phone_number: form.get("phone_number") || null,
            password: form.get("password"),
          }),
        });
        notify("Аккаунт создан — теперь войди с email и паролем");
        switchMode("login");
        return;
      }

      if (mode === "2fa") {
        const result = await request<{ access_token: string; user: User }>("/auth/login/verify", {
          method: "POST",
          body: jsonBody({ challenge_id: challengeId, code: form.get("code") }),
        });
        await onSuccess(result.user, result.access_token);
        return;
      }

      // mode === "login"
      const result = await request<{
        access_token?: string;
        user?: User;
        twofa_required?: boolean;
        challenge_id?: string;
        message?: string;
      }>("/auth/login", {
        method: "POST",
        body: jsonBody({ identifier: form.get("identifier"), password: form.get("password") }),
      });

      if (result.twofa_required && result.challenge_id) {
        setChallengeId(result.challenge_id);
        setTwoFaMessage(result.message ?? "Код подтверждения отправлен на вашу почту.");
        setLocalMode("2fa");
        setMode("2fa");
        return;
      }

      await onSuccess(result.user!, result.access_token!);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setLoading(false);
    }
  }

  const eyebrow =
    mode === "login" ? "СНОВА РАДЫ ТЕБЯ ВИДЕТЬ"
    : mode === "register" ? "ДОБРО ПОЖАЛОВАТЬ В КЛУБ"
    : mode === "2fa" ? "ПОДТВЕРЖДЕНИЕ ВХОДА"
    : "ВОССТАНОВЛЕНИЕ ДОСТУПА";

  const heading =
    mode === "login" ? "Войти в аккаунт"
    : mode === "register" ? "Создать аккаунт"
    : mode === "2fa" ? "Двухфакторная аутентификация"
    : "Восстановить доступ";

  const subtext =
    mode === "login" ? "Продолжай свой путь к результату."
    : mode === "register" ? "Твои тренировки и цели — в одном месте."
    : mode === "2fa" ? twoFaMessage
    : challengeId ? "Введи код из письма и придумай новый пароль." : "Укажи email, который использовал при регистрации.";

  const submitLabel =
    mode === "login" ? "Войти"
    : mode === "register" ? "Зарегистрироваться"
    : mode === "2fa" ? "Подтвердить"
    : challengeId ? "Изменить пароль" : "Отправить код";

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="auth-modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button className="modal-close icon-button" onClick={onClose} aria-label="Закрыть"><X size={19} /></button>
        <div className="auth-brand">
          <span className="brand-mark"><Dumbbell size={16} strokeWidth={2} /></span>
          <span className="eyebrow">ZAL</span>
        </div>
        <div className="eyebrow">{eyebrow}</div>
        <h2 id="auth-title">{heading}</h2>
        <p>{subtext}</p>
        <form className="auth-form" onSubmit={(event) => void submit(event)}>
          {mode === "register" && (
            <>
              <label>Имя<input name="first_name" autoComplete="given-name" required maxLength={50} /></label>
              <label>Фамилия<input name="last_name" autoComplete="family-name" required maxLength={50} /></label>
              <label>Email<input name="email" type="email" autoComplete="email" required /></label>
              <label>Телефон <span className="optional-label">необязательно</span><input name="phone_number" type="tel" autoComplete="tel" placeholder="+7 ..." /></label>
            </>
          )}
          {mode === "login" && <label>Email или телефон<input name="identifier" autoComplete="username" required /></label>}
          {mode === "recovery" && !challengeId && <label>Email<input name="email" type="email" autoComplete="email" required /></label>}
          {mode === "recovery" && challengeId && (
            <>
              <label>Код из письма<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required /></label>
              <label>Новый пароль<input name="new_password" type="password" autoComplete="new-password" minLength={10} required /><small className="field-hint">Не менее 10 символов</small></label>
            </>
          )}
          {mode === "2fa" && (
            <label>
              Код из письма
              <input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required autoFocus />
              <small className="field-hint">Введите 6-значный код, который мы отправили на вашу почту</small>
            </label>
          )}
          {mode !== "recovery" && mode !== "2fa" && (
            <label>Пароль
              <input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={mode === "register" ? 10 : 1} required />
              {mode === "register" && <small className="field-hint">Не менее 10 символов</small>}
            </label>
          )}
          {error && <InlineError message={error} />}
          <button className="button button-yellow button-wide" type="submit" disabled={loading}>
            {loading ? "Подождите..." : submitLabel} <ArrowRight size={16} />
          </button>
        </form>
        {mode === "2fa" && (
          <button className="recovery-link" onClick={() => switchMode("login")}>
            Вернуться к форме входа
          </button>
        )}
        {(mode === "login" || mode === "register") && (
          <div className="auth-switch">
            {mode === "login" ? "Ещё нет аккаунта?" : "Уже зарегистрирован?"}
            <button onClick={() => switchMode(mode === "login" ? "register" : "login")}>
              {mode === "login" ? "Создать аккаунт" : "Войти"}
            </button>
          </div>
        )}
        {mode === "login" && (
          <button className="recovery-link" onClick={() => switchMode("recovery")}>
            Забыли пароль или логин?
          </button>
        )}
        {mode === "recovery" && challengeId && (
          <button className="recovery-link" onClick={() => setChallengeId("")}>
            Отправить запрос повторно
          </button>
        )}
        <div className="auth-secure"><ShieldCheck size={14} /> Твои данные защищены</div>
      </section>
    </div>
  );
}

export default App;
