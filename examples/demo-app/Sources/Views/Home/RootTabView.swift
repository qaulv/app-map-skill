import SwiftUI

// Invented demo app for the App Map skill. Not a real product.
struct RootTabView: View {
    var body: some View {
        TabView {
            NavigationStack { HomeView() }.tabItem { Label("Trails", systemImage: "map") }
            NavigationStack { SettingsView() }.tabItem { Label("Settings", systemImage: "gear") }
        }
    }
}
