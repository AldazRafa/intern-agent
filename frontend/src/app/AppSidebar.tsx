import { BookOpen, Briefcase, ClipboardList, Plus, ShieldCheck, UserRound, type LucideIcon } from "lucide-react"
import { NavLink, useLocation, useNavigate } from "react-router"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar.tsx"
import { navItems, type NavItem } from "../nav.ts"
import { useSession } from "../store/session.ts"
import { useUi } from "../store/ui.ts"

const ICONS: Record<NavItem["id"], LucideIcon> = {
  profile: UserRound,
  courses: BookOpen,
  matches: Briefcase,
  prepare: ClipboardList,
  admin: ShieldCheck,
}

export function AppSidebar() {
  const demoMode = useUi((state) => state.health.demoMode)
  const passport = useSession((state) => state.passport)
  const clearPassport = useSession((state) => state.clearPassport)
  const navigate = useNavigate()
  const { pathname } = useLocation()

  function newSession() {
    if (passport && !window.confirm("Start a new session? The passport and matches are removed.")) {
      return
    }
    clearPassport()
    void navigate("/profile")
  }

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <div className="px-2 py-1 group-data-[collapsible=icon]:hidden">
          <p className="text-base font-semibold">InternAgent</p>
          <p className="text-xs text-muted-foreground">Local internship copilot</p>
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
      </SidebarContent>
      {passport ? (
        <SidebarFooter>
          <p className="truncate px-2 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden">
            Passport: {passport.student_id}
          </p>
        </SidebarFooter>
      ) : null}
      <SidebarRail />
    </Sidebar>
  )
}
