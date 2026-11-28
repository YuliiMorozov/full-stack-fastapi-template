import type { UserRole } from "@/client"
import {
  FormControl,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { ROLE_LABELS, USER_ROLES } from "@/lib/roles"

interface UserRoleSelectProps {
  value: UserRole
  onChange: (value: UserRole) => void
}

export default function UserRoleSelect({
  value,
  onChange,
}: UserRoleSelectProps) {
  return (
    <FormItem>
      <FormLabel>Role</FormLabel>
      <Select value={value} onValueChange={onChange}>
        <FormControl>
          <SelectTrigger className="w-full">
            <SelectValue />
          </SelectTrigger>
        </FormControl>
        <SelectContent>
          {USER_ROLES.map((role) => (
            <SelectItem key={role} value={role}>
              {ROLE_LABELS[role]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <FormMessage />
    </FormItem>
  )
}
