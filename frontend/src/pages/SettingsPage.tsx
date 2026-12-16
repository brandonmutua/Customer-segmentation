import ApiInfoCard from '../components/settings/ApiInfoCard'
import PreferencesCard from '../components/settings/PreferencesCard'

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          The API has no user accounts, so there are no personal settings on the server. Below are the choices this app
          keeps in your own browser, and how the API itself is limited.
        </p>
      </div>
      <PreferencesCard />
      <ApiInfoCard />
    </div>
  )
}
