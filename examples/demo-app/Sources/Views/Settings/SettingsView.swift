import SwiftUI

struct SettingsView: View {
    @State private var showPaywall = false
    var body: some View {
        List {
            NavigationLink("Export trips") { ExportView() }
                .accessibilityIdentifier("settings_export")
            Button("Upgrade") { showPaywall = true }
        }
        .navigationTitle("Settings")
        .sheet(isPresented: $showPaywall) { PaywallView() }
    }
}

struct ExportView: View {
    var body: some View { Text("Export as GPX").navigationTitle("Export") }
}
