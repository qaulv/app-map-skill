import SwiftUI

struct HomeView: View {
    @State private var showNewTrip = false
    let trips: [Trip] = Trip.samples

    var body: some View {
        List(trips) { trip in
            NavigationLink {
                TripDetailView(trip: trip)
            } label: {
                TripRow(trip: trip)
            }
            .accessibilityIdentifier("home_trip_row_\(trip.id)")
        }
        .navigationTitle("Trails")
        .toolbar {
            Button("New") { showNewTrip = true }
                .accessibilityIdentifier("home_new_trip")
        }
        .sheet(isPresented: $showNewTrip) {
            NewTripSheet()
        }
    }
}
