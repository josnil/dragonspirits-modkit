# coding: utf-8
# Dragon Spirits / RGSS3. Never evaluate project text. The local Ruby
# functions are separate from both Mods/ and the MCP project format.
load "ModKit/contracts.rb"
load "ModKit/rm_import.rb"
module DSMods
  STATS = %w[生命 攻击 防御 魔攻 魔防 敏捷]
  TILES = {'.'=>1545, '='=>1606, '+'=>2528, '*'=>3200, '~'=>2048}
  DECOR = {'#'=>125, 'o'=>26, ':'=>34, 'P'=>121}
  TYPES = %w[water fire thunder earth wind light dark]
  class Reader
    # The editor emits UTF-8 JSON with integers only. RGSS has no JSON gem.
    def initialize(path)
      raise 'File too large' if File.size(path) > 1048576
      s = File.open(path,'rb'){|f| f.read}.force_encoding('UTF-8').sub(/\A\uFEFF/,'')
      @tokens = s.scan(/"(?:[^"\\]|\\.)*"|-?\d+|true|false|null|[^\s]/).reverse
    end
    def pop
      @tokens.pop or raise 'Unexpected end of JSON'
    end
    def read(depth=0)
      raise 'Too deep' if depth>12
      t = pop
      case t
      when '{','['
        obj = t=='{' ? {} : []
        stop = t=='{' ? '}' : ']'
        unless @tokens.last==stop
          loop do
            if t=='{'
              key=read(depth+1)
              raise 'Invalid JSON key' unless key.is_a?(String) && pop==':' && !obj.key?(key)
              obj[key]=read(depth+1)
            else
              obj << read(depth+1)
            end
            break unless @tokens.last==','
            pop
          end
        end
        raise 'Unclosed JSON' unless pop==stop
        obj
      when 'true' then true
      when 'false' then false
      when 'null' then nil
      when /\A-?\d+\z/ then t.to_i
      when /\A"/
        t[1...-1].gsub(/\\(u[0-9a-fA-F]{4}|.)/) do
          esc=$1
          esc.size==5 ? [esc[1..-1].hex].pack('U') : {'n'=>"\n",'t'=>"\t",'r'=>"\r"}.fetch(esc,esc)
        end
      else raise "Invalid JSON token #{t}"
      end
    end
    def parse
      obj=read
      raise 'Trailing JSON' unless @tokens.empty?
      obj
    end
  end

  class << self
    attr_reader :maps,:stories,:projects,:art,:talents,:equips,:profile
    def log(text)
      File.open('Mods/runtime.log','ab'){|f| f.puts("#{Time.now}  #{text}")} rescue nil
    end
    def gid(slot, local)
      raise 'Bad local ID' unless (1..99).include?(local)
      1000 + slot*100 + local
    end
    def ref(slot,v)
      return resolve(v) if v.is_a?(String) && v.include?(':')
      v.is_a?(Integer) ? v : gid(slot,v[1..-1].to_i)
    end

    # The checksum detects edits made after enabling a function. Trust is
    # given to the local scripts directory, not to arbitrary project files.
    def register_local(slug,kind,id,local)
      file="ModKit/LocalScripts/#{slug}/#{kind}_#{local}.rb"
      return unless File.file?(file)
      text=File.open(file,'rb'){|f|f.read}.force_encoding('UTF-8')
      header,_,source=text.partition("\n")
      return if header.start_with?('# DSLOCAL 1 0 ')
      raise 'Local script changed; enable it again in editor' unless
        header=="# DSLOCAL 1 1 #{Zlib.crc32(source)}" && source.start_with?('lambda do |')
      fn=RubyVM::InstructionSequence.compile(source,file,file,2).eval
      raise 'Expected lambda' unless fn.is_a?(Proc) && fn.lambda?
      @local[[kind,id]]=[fn,file]
      log("Local ON #{file}")
    rescue SyntaxError,StandardError => e
      log("Local skipped #{file} #{e.inspect}")
    end

    def hook(kind,id,*args)
      entry=@local[[kind,id]]
      return nil unless entry
      value=entry[0].call(*args)
      if kind=='talents' || kind=='relics'
        raise 'Expected a rate from 0 to 5' unless value.is_a?(Numeric) && value>=0 && value<=5
      end
      value
    rescue StandardError,ScriptError,SystemStackError => e
      @local.delete([kind,id])
      log("Local disabled this session #{entry[1]} #{e.inspect} #{e.backtrace.first(3).join(' ')}")
      nil
    end

    def boot
      @local={}
      @icon_files=[]
      @icon_atlas=nil
      @maps,@stories,@art,@talents,@equips,@projects={},{},{},{},{},{}
      @profile=nil
      load_order.each do |path,p|
        begin
          slot=p.fetch('slot')
          raise 'Slot conflict' unless (1..80).include?(slot) && !@projects.key?(slot)
          raise 'Invalid slug' unless p['slug'] =~ /\A[a-z][a-z0-9_]{0,31}\z/ && File.basename(path,'.json')==p['slug']
          install(slot,p)
          @projects[slot]=p
          log("OK #{path} slot=#{slot}")
        rescue StandardError => e
          log("ERROR #{path} #{e.inspect} #{e.backtrace.first(4).join(' ')}")
          msgbox("MOD 加载失败 #{path}\n#{e.message}\n详见 Mods/runtime.log")
          exit
        end
      end
      index_combat
      return if @projects.empty?
      names=@projects.keys.sort.map{|k| "#{k}_#{@projects[k]['slug']}"}.join('-')
      @profile='Save/DSMods/'+(names.size>100 ? Zlib.crc32(names).to_s : names)
      ['Save','Save/DSMods',@profile,@profile+'/backup'].each{|d|Dir.mkdir(d) unless File.directory?(d)}
    end

    def install(slot,p)
      staged={}
      %w[skills talents relics dragons maps stories].each do |kind|
        staged[kind]={}
        p.fetch(kind).each do |r|
          id=gid(slot,r.fetch('id'))
          raise "Duplicate #{kind} #{id}" if staged[kind].key?(id)
          staged[kind][id]=r
          key=kind=='relics' && r['kind']=='收藏' ? 'collections' : kind
          register_local(p['slug'],key,id,r['id'])
          %w[ai battle].each{|k|register_local(p['slug'],k,id,r['id'])} if kind=='dragons'
        end
      end
      if p['entry']!=0
        staged['maps'].fetch(gid(slot,p['entry']))
      end
      skills,talents,items,equips,dragons,groups,foes={},{},{},{},{},{},{}
      staged['skills'].each do |id,r|
        s=Data_Skill.new
        s.id,s.name,s.desc,s.icon=id,r['name'],r['desc'],r['icon']
        s.type=TYPES.fetch(TYPES.index(r['element'])).to_sym
        s.category={'物理'=>1,'魔法'=>2,'辅助'=>3}.fetch(r['category'])
        s.power,s.sp_cost=r['power'],r['cost']
        raise "Animation #{r['animation']}" unless r['animation']==0 || $data_animations[r['animation']]
        skills[id]=s
      end
      staged['talents'].each do |id,r|
        a=Data_Talent.new
        a.id,a.name,a.desc,a.icon=id,r['name'],r['desc'],r['icon']
        talents[id]=a
      end
      staged['relics'].each do |id,r|
        icon=r['icon']
        path="Mods/#{p['slug']}/i_#{r['id']}.png"
        if File.file?(path)
          @icon_base ||= [720,Cache.system('Iconset').height/24*16].max
          icon=@icon_base+@icon_files.length
          @icon_files << path
        end
        if r['kind']=='收藏'
          a=RPG::Item.new
          a.id,a.name,a.description,a.icon_index=id,r['name'],r['desc'],icon
          a.instance_variable_set(:@cat,4)
          a.instance_variable_set(:@rarity,r['rarity'])
          a.attr_mod=[0]*6
          a.scope=0
          a.occasion=3
          a.consumable=false
          a.collection_attr_gain=[STATS.index(r['stat']) || :all,r['gain']]
          hook('collections',id,a,slot)
          items[id]=a
        else
          a=Data_HoldItem.new
          a.id,a.name,a.desc,a.icon=id,r['name'],r['desc'],icon
          a.rarity,a.price,a.category=r['rarity'],r['price'],1
          a.instance_variable_set(:@sell_price,0)
          equips[id]=a
        end
      end
      staged['dragons'].each do |id,r|
        d=Data_Creature.new
        d.id,d.name,d.desc,d.area=id,r['name'],r['desc'],r['area']
        d.type=TYPES.fetch(TYPES.index(r['element'])).to_sym
        d.base_params=r['stats']
        d.base_talents=r['talents'].map{|v|ref(slot,v)}
        d.base_talents.each{|v| raise "Talent #{v}" unless talents[v] || $data_talents[v]}
        pool=r['skills'].map{|v|ref(slot,v)}
        pool.each{|v| raise "Skill #{v}" unless skills[v] || $data_skills[v]}
        raise 'Need four skills and two talents' unless pool.size>=4 && d.base_talents.size==2
        d.base_skills={}
        pool.each_with_index{|v,i|d.base_skills[i]=v}
        d.capture_chance=100
        d.capture_pool=contract(r,id,p['slug'])
        d.rarity=r['stars'] || 2
        top=(0..5).sort_by{|i|-d.base_params[i]}.first(2)
        d.instance_variable_set(:@ev_gain,{top[0]=>12,top[1]=>8})
        dragons[id]=d
        foes[id]=enemy(id,r,pool)
        group=RPG::Troop.new
        group.id,group.name=id,id.to_s
        group.pages << RPG::Troop::Page.new if group.pages.empty?
        groups[id]=group
      end
      maps={}
      staged['maps'].each do |id,r|
        raise 'Map collision' if File.exist?("Data/Map#{id}.rvdata2")
        maps[id]=build_map(slot,r,staged['stories'])
        hook('maps',id,maps[id],slot)
      end
      # No project is published until all references above have been resolved.
      skills.each{|id,s|bind_skill(id,staged['skills'][id],s)}
      $data_skills.merge!(skills)
      $data_talents.merge!(talents)
      $data_holditems.merge!(equips)
      items.each{|id,a|$data_items[id]=a}
      dragons.each do |id,d|
        $data_creatures[id]=d
        $skill_learnings[id]=d.base_skills
        @art[id]=[p['slug'],staged['dragons'][id]['id'],staged['dragons'][id]['art']]
        $data_enemies[id]=foes[id]
        $data_troops[id]=groups[id]
      end
      @maps.merge!(maps)
      @stories.merge!(staged['stories'])
      @talents.merge!(staged['talents'])
      equips.each_key{|id|@equips[id]=staged['relics'][id]}
    end

    def icon_atlas(src)
      return src if !@icon_files || @icon_files.empty?
      return @icon_atlas if @icon_atlas && !@icon_atlas.disposed? && @icon_count==@icon_files.size
      sheet=Bitmap.new(384,((@icon_base+@icon_files.size+15)/16)*24)
      sheet.blt(0,0,src,src.rect)
      @icon_files.each_with_index do |path,i|
        begin
          img=Bitmap.new(path)
          n=@icon_base+i
          sheet.stretch_blt(Rect.new(n%16*24,n/16*24,24,24),img,img.rect)
          img.dispose
        rescue StandardError => e
          log("Icon #{path} #{e.inspect}")
        end
      end
      @icon_count=@icon_files.size
      @icon_atlas=sheet
    end

    def enemy(id,r,pool)
      e=RPG::Enemy.new
      e.id,e.name,e.gold=id,"DSMod#{id}",r['gold']
      e.instance_variable_set(:@iv,e.gen(Array.new(6){0..20}))
      e.instance_variable_set(:@ev,e.gen_ev(r['level']))
      e.instance_variable_set(:@skills,lambda{|c|pool.first(4)})
      e.instance_variable_set(:@talents,lambda{|t|t})
      e
    end
    def bind_skill(id,r,s)
      method="s_#{id}".to_sym
      anim=r['animation']
      MyAnimationIds[id]=anim>0 ? [[anim.to_s]] : []
      Skill_Scripts.send(:define_method,method) do
        if anim>0
          show_anim(anim,s.category==3 ? subject : target)
          wait(6)
        end
        damage=s.category==3 ? 0 : target_damage
        subject_restore_hp_percent(r['heal']/100.0) if r['heal']>0
        subject_restore_sp(r['sp']) if r['sp']>0
        stat=DSMods::STATS.index(r['buff'])
        subject_add_buff(stat,r['stages']) if stat && stat>0
        down=DSMods::STATS.index(r['debuff'])
        target_add_debuff(down,r['stages']) if down && down>0
        DSMods.hook('skills',id,self,subject,target,s,damage.is_a?(Numeric) ? damage : 0)
        wait_for_anim if anim>0
      end
      Dummy_Scripts.send(:define_method,method){target_damage if s.category!=3}
    end

    # VX Ace floor autotiles. Missing sides select a shape group. Concave
    # corners index the variants within the group.
    SHAPES = [[0,0,1,2,3],[16,1,2],[20,2,3],[34,2],
              [24,3,0],[32],[36,3],[42],[28,0,1],[40,1],[33],[45],
              [38,0],[44],[43],[46]]
    def shape(rows,x,y)
      here=rows[y][x]
      missing=lambda do |dx,dy|
        nx,ny=x+dx,y+dy
        nx>=0 && ny>=0 && ny<rows.size && nx<rows[0].size && rows[ny][nx]!=here
      end
      sides=0
      [[-1,0],[0,-1],[1,0],[0,1]].each_with_index{|v,i|sides+=1<<i if missing.call(*v)}
      base,*corners=SHAPES[sides]
      corners.each_with_index do |c,i|
        delta=[[-1,-1],[1,-1],[1,1],[-1,1]][c]
        base+=1<<i if missing.call(*delta)
      end
      base
    end

    def build_map(slot,r,stories)
      rows=r['rows']
      w,h=rows.first.size,rows.size
      raise 'Map size' unless (1..100).include?(w) && (1..100).include?(h)
      map=RPG::Map.new(w,h)
      map.tileset_id=1
      map.display_name=r['name']
      map.specify_battleback=true
      map.battleback1_name=map.battleback2_name='default'
      rows.each_with_index do |row,y|
        w.times do |x|
          symbol=row[x]
          tile=DECOR[symbol] ? 1545 : TILES.fetch(symbol)
          tile+=shape(rows,x,y) if tile>=2048
          map.data[x,y,0]=tile
          map.data[x,y,2]=DECOR[symbol] || 0
        end
      end
      rows.each_with_index do |row,y|
        w.times do |x|
          next unless row[x]=='P'
          3.times do |j|
            3.times do |i|
              xx,yy=x+i-1,y+j-2
              next if xx<0 || yy<0 || xx>=w || yy>=h || map.data[xx,yy,2]!=0
              map.data[xx,yy,2]=104+j*8+i
            end
          end
        end
      end
      import_rm(map,slot,r['rm'],w,h) if r['rm']
      stories.each do |id,s|
        next unless s['map']==r['id']
        ev=RPG::Event.new(s['x'],s['y'])
        ev.id=s['id']
        ev.id+=100 while map.events.key?(ev.id)
        ev.name="DSMod_#{id}"
        page=ev.pages.first
        touch=s['trigger']=='踩踏'
        page.trigger=touch ? 1 : 0
        page.priority_type=touch ? 0 : 1
        page.step_anime=true
        page.direction_fix=true
        raise 'Invalid graphic' unless %w[!$Blueflame $crystal !$chest !$arrow !$Flame_4c].include?(s['graphic'])
        page.graphic.character_name=s['graphic']
        page.list=[RPG::EventCommand.new(970,0,[slot,id]),RPG::EventCommand.new]
        map.events[ev.id]=ev
      end
      map
    end

    def factor(c,skill,side,other=nil)
      rate=1.0
      list=[]
      (c.instance_variable_get(:@active_talents) || []).each do |id|
        list << ['talents',id,@talents[id]] if @talents[id] && c.talent?(id)
      end
      it=c.hold_item
      list << ['relics',it.id,@equips[it.id]] if it && @equips[it.id] && c.item?(it.id)
      list.each do |kind,id,r|
        base=1.0
        if r['direction']==side && (r['element']=='all' || r['element']==skill.type.to_s) &&
           c.hp*100 <= c.mhp*r['below']
          base+=(side=='攻击' ? 1 : -1)*r['percent']/100.0
        end
        rate*=(hook(kind,id,c,other,skill,side,base) || base)
      end
      rate
    end
  end
end

class << DataManager
  alias ds_original_database load_database
  def load_database
    ds_original_database
    DSMods.boot
  end
  # Existing saves remain readable until a matching MOD slot has been written.
  alias ds_filename make_filename
  alias ds_backup make_backup_filename
  alias ds_write save_game_without_rescue
  alias ds_delete delete_save_file
  alias ds_exists save_file_exists?
  def save_file_exists?
    ds_exists || (DSMods.profile && !Dir.glob(DSMods.profile+'/Save*.rvdata2').empty?)
  end
  def make_filename(index)
    if DSMods.profile
      f=sprintf('%s/Save%02d.rvdata2',DSMods.profile,index+1)
      return f if @ds_writing || File.file?(f)
    end
    ds_filename(index)
  end
  def make_backup_filename(index)
    return ds_backup(index) unless DSMods.profile
    sprintf('%s/backup/Save%02d.rvdata2',DSMods.profile,index+1)
  end
  def save_game_without_rescue(*args)
    @ds_writing=true
    ds_write(*args)
  ensure
    @ds_writing=false
  end
  def delete_save_file(index)
    @ds_writing=true
    ds_delete(index)
  ensure
    @ds_writing=false
  end
end

class RPG::Enemy
  alias ds_find_creature find_creature
  def find_creature(str)
    return $data_creatures[id] if str=="DSMod#{id}" && DSMods.art[id]
    ds_find_creature(str)
  end
end

class RPG::Troop
  alias ds_apply apply
  def apply
    return ds_apply unless DSMods.art[id]
    dragon=$data_enemies[id].apply
    DSMods.hook('dragons',id,dragon,dragon.creature,(id-1000)/100)
    dragon.restore_all
    [dragon]
  end
end

class Game_Party
  alias ds_bestiary add_all_bestiary_members
  def add_all_bestiary_members
    ds_bestiary
    DSMods.art.each_key{|id|add_bestiary_members(id)}
  end
end

class Game_Creature
  alias ds_power get_power
  def get_power(skill,user,recur=true)
    power,color=ds_power(skill,user,recur)
    if DSMods.profile
      multiplier=DSMods.factor(user,skill,'攻击',self)*DSMods.factor(self,skill,'防守',user)
      scene=SceneManager.scene
      multiplier*=scene.ds_mod_power(user) if scene.respond_to?(:ds_mod_power)
      power*=multiplier unless multiplier==1.0
    end
    [power,color]
  end
end

class << Cache
  alias ds_system system
  def system(filename)
    base=ds_system(filename)
    filename=='Iconset' ? DSMods.icon_atlas(base) : base
  end
  alias ds_bitmap load_bitmap
  def load_bitmap(folder,file,*args)
    if DSMods.art && file.to_s =~ /\A(d_|DragonCards[\\\/]c_)(\d+)\z/
      prefix,id=$1,$2.to_i
      if entry=DSMods.art[id]
        slug,local,source=entry
        base="Mods/#{slug}/"+(prefix=='d_' ? 'd_' : 'c_')+local.to_s
        return ds_bitmap('',base,*args) if File.file?(base+'.png')
        file=prefix+source.to_s
      end
    end
    ds_bitmap(folder,file,*args)
  end
end

# Both the map scene and the save preview call the private load_data method.
module DSModMapSource
  def load_data(path)
    if DSMods.maps && path =~ /\AData\/Map(\d+)\.rvdata2\z/i && (map=DSMods.maps[$1.to_i])
      return Marshal.load(Marshal.dump(map))
    end
    super
  end
  private :load_data
end
class Game_Map
  include DSModMapSource
end
load 'ModKit/extensions.rb'
