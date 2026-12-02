import { BookOpen, Briefcase, ClipboardList, Info, ListChecks, MessageSquare, Plus, ShieldCheck, SlidersHorizontal, UserRound, type LucideIcon } from "lucide-react"
import { NavLink, useLocation, useNavigate } from "react-router"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar.tsx"
import { navItems, type NavItem } from "../nav.ts"
import { useSession } from "../store/session.ts"
import { useChat } from "../store/chat.ts"
import { useUi } from "../store/ui.ts"

const HISTORY = 8

const ICONS: Record<NavItem["id"], LucideIcon> = {
  profile: UserRound,
  courses: BookOpen,
  matches: Briefcase,
  prepare: ClipboardList,
  preferences: SlidersHorizontal,
  applications: ListChecks,
  admin: ShieldCheck,
}

export function AppSidebar() {
  const demoMode = useUi((state) => state.health.demoMode)
  const passport = useSession((state) => state.passport)
  const clearPassport = useSession((state) => state.clearPassport)
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const threads = useChat((state) => state.threads)
  const activeId = useChat((state) => state.activeId)
  const openThread = useChat((state) => state.openThread)
  const newThread = useChat((state) => state.newThread)

  function newSession() {
    if (passport && !window.confirm("Start a new session? The passport and matches are removed.")) {
      return
    }
    clearPassport()
    newThread()
    void navigate("/profile")
  }

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <div className="flex items-center gap-2 px-2 py-1">
          <img src="/logo-mark.png" alt="InternAgent" width={24} height={24} className="size-6 shrink-0" />
          <div className="min-w-0 group-data-[collapsible=icon]:hidden">
            <p className="text-base font-semibold leading-none">InternAgent</p>
            <p className="mt-1 text-xs text-muted-foreground">Internship copilot</p>
          </div>
        </div>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton tooltip="New session" onClick={newSession}>
              <Plus />
              <span>New session</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              {navItems(demoMode).map((item) => {
                const Icon = ICONS[item.id]
                return (
                  <SidebarMenuItem key={item.id}>
                    <SidebarMenuButton asChild isActive={pathname === item.path} tooltip={item.label}>
                      <NavLink to={item.path}>
                        <Icon />
                        <span>{item.label}</span>
                      </NavLink>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
        <SidebarGroup className="group-data-[collapsible=icon]:hidden">
          <SidebarGroupLabel>Chat history</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  isActive={pathname === "/chat" && activeId === null}
                  onClick={() => {
                    newThread()
                    void navigate("/chat")
                  }}
                >
                  <MessageSquare />
                  <span>New chat</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              {threads.slice(0, HISTORY).map((thread) => (
                <SidebarMenuItem key={thread.id}>
                  <SidebarMenuButton
                    isActive={pathname === "/chat" && activeId === thread.id}
                    onClick={() => {
                      openThread(thread.id)
                      void navigate("/chat")
                    }}
                  >
                    <span>{thread.title}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton asChild tooltip="About">
              <NavLink to="/landing">
                <Info />
                <span>About</span>
              </NavLink>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
        {passport ? (
          <p className="truncate px-2 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden">
            Passport: {passport.student_id}
          </p>
        ) : null}
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
