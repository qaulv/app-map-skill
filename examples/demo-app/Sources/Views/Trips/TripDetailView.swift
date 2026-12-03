import SwiftUI

struct TripDetailView: View {
    let trip: Trip
    @State private var photo: TripPhoto?
    var body: some View {
        ScrollView {
            if trip.isLoading { ProgressView() }  // blocks: nothing else shows until the load ends
            ForEach(trip.photos) { p in
                Button { photo = p } label: { AsyncImage(url: p.url) }
            }
        }
        .navigationTitle(trip.name)
        .fullScreenCover(item: $photo) { p in
            PhotoViewer(photo: p)
        }
    }
}

struct PhotoViewer: View {
    let photo: TripPhoto
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        AsyncImage(url: photo.url)
            .overlay(alignment: .topTrailing) { Button("Close") { dismiss() } }
    }
}
