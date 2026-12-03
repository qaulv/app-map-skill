import SwiftUI

struct Trip: Identifiable { let id: Int; let name: String; var isLoading = false; var photos: [TripPhoto] = []
    static let samples = [Trip(id: 1, name: "Ridge Loop"), Trip(id: 2, name: "Lakeside, the long way round, with the steep detour")] }
struct TripPhoto: Identifiable { let id: Int; let url: URL? }
struct TripRow: View { let trip: Trip; var body: some View { Text(trip.name) } }
