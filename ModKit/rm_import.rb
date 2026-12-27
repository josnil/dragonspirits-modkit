# coding: utf-8
module DSMods
  def self.import_rm(map,slot,rm,w,h)
    ts=rm.fetch('tileset')
    if $data_tilesets[ts]
      map.tileset_id=ts
    else
      log("Missing tileset #{ts}, using 1")
    end
    values=rm.fetch('tiles').unpack('m')[0].unpack('v*')
    raise 'Map size mismatch' unless values.size==4*w*h
    values.each_with_index{|v,i|map.data[i%w,(i/w)%h,i/(w*h)]=v}
    rm['events'].each do |id,x,y,pages|
      ev=RPG::Event.new(x,y)
      ev.id=id
      ev.name="Imported_#{id}"
      ev.pages.clear
      pages.each do |trigger,priority,file,index,dir,tile,letter,commands|
        page=RPG::Event::Page.new
        page.trigger=trigger
        page.priority_type=priority
        unless letter.empty?
          page.condition.self_switch_valid=true
          page.condition.self_switch_ch=letter
        end
        g=page.graphic
        g.tile_id=tile
        if !file.empty? && !file.match(/[\\\/:]/) && !file.include?('..')
          g.character_name=['.png','.rvdata2'].any?{|ext|File.file?("Graphics/Characters/"+file+ext)} ? file : '$crystal'
        end
        g.character_index=index
        g.direction=dir
        page.list=commands.map do |code,indent,a|
          raise 'Unsafe map event' unless [0,101,401,102,402,403,404,111,411,412,115,123,201,214,221,222,230].include?(code)
          raise 'Unsafe condition' if code==111 && a[0]!=2
          if code==201
            raise 'Indirect transfer' unless a[0]==0
            a=a.dup
            a[1]=gid(slot,a[1])
          end
          RPG::EventCommand.new(code,indent,a)
        end
        page.list << RPG::EventCommand.new if page.list.empty? || page.list.last.code!=0
        ev.pages << page
      end
      map.events[id]=ev
    end
  end
end
