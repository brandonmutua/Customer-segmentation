import NotAvailable from '../components/NotAvailable'

export default function SettingsPage() {
  return (
    <NotAvailable
      title="Settings"
      summary="The API has no user accounts, so there are no personal settings to manage."
      missing={[
        { title: 'User accounts and sign-in', detail: 'The API is open and read-only by design.' },
        { title: 'Saved preferences', detail: 'Nothing is stored per user.' },
      ]}
      note="The address of the API is fixed when the app is built, not chosen inside the app."
    />
  )
}
