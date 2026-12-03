import SwiftUI

struct NewTripSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    var body: some View {
        NavigationStack {
            Form { TextField("Trail name", text: $name) }
                .navigationTitle("New trip")
                .toolbar { Button("Done") { dismiss() } }
        }
    }
}
